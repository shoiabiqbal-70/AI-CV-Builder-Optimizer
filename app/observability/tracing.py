"""Records every agent step: time, tokens, cost and errors. CV text is never recorded."""

import asyncio
import json
import logging
import secrets
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

import httpx2 as httpx

from app.config import PRICES, Settings

log = logging.getLogger("cv_builder")


@dataclass
class Step:
    """One agent step. It holds numbers and names only, so there is nothing private to leak."""

    agent: str
    started: float = field(default_factory=time.time)
    latency_ms: int = 0
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0
    error: str = ""


@dataclass
class Trace:
    """All steps of one API call or one evaluation run."""

    session_id: str
    path: str
    steps: list[Step] = field(default_factory=list)


# Context variables give each request its own trace, even when many requests run at the same time.
_trace: ContextVar[Trace | None] = ContextVar("trace", default=None)
_step: ContextVar[Step | None] = ContextVar("step", default=None)


@asynccontextmanager
async def start_trace(session_id: str, path: str, on_finish: Callable[[Trace], Awaitable[None]] | None = None) -> AsyncIterator[Trace]:
    """Collect the steps that run inside this block, then hand them to on_finish."""
    trace = Trace(session_id, path)
    token = _trace.set(trace)
    try:
        yield trace
    finally:
        _trace.reset(token)
        if on_finish:
            try:
                await on_finish(trace)
            except Exception as error:  # monitoring must never break the user's request
                log.warning("saving a trace failed: %s", type(error).__name__)


@asynccontextmanager
async def step(agent: str) -> AsyncIterator[Step]:
    """Time one agent step and attach it to the current trace."""
    current = Step(agent)
    token = _step.set(current)
    clock = time.perf_counter()
    try:
        yield current
    except Exception as error:
        current.error = type(error).__name__  # the class name only: messages may quote CV text
        raise
    finally:
        current.latency_ms = int((time.perf_counter() - clock) * 1000)
        _step.reset(token)
        if trace := _trace.get():
            trace.steps.append(current)
            log.info("session=%s agent=%s ms=%d error=%s", trace.session_id[:8], agent, current.latency_ms, current.error or "-")


def record_usage(model: str, input_tokens: int, output_tokens: int) -> None:
    """Called by the AI client after each call. Adds tokens and cost to the running step."""
    if current := _step.get():
        price_in, price_out = PRICES.get(model, (0.0, 0.0))
        current.model = model
        current.input_tokens += input_tokens
        current.output_tokens += output_tokens
        current.cost += (input_tokens * price_in + output_tokens * price_out) / 1_000_000


class LangfuseExporter:
    """Sends steps to Langfuse with OpenTelemetry's JSON format, a plain HTTP request."""

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        """Read the Langfuse settings. Without them, nothing is sent. Tests pass their own transport."""
        self.settings, self.transport = settings, transport
        has_keys = bool(settings.langfuse_secret_key and settings.langfuse_project_id)
        self.enabled = has_keys and settings.llm_provider != "fake"  # practice runs would fill the dashboard with numbers that mean nothing
        self.url = settings.langfuse_base_url.rstrip("/") + "/api/public/otel/v1/traces"
        self.headers = {
            "Authorization": f"Bearer {settings.langfuse_secret_key}",
            "langfuse-project-id": settings.langfuse_project_id,
            "x-langfuse-ingestion-version": "4",
        }

    @staticmethod
    def build_payload(trace: Trace) -> dict:
        """Turn a trace into OpenTelemetry spans: one parent span with one child per agent step."""
        trace_id, root_id = secrets.token_hex(16), secrets.token_hex(8)
        now = time.time()

        def span(name: str, start: float, end: float, attributes: dict, parent: str = "", error: str = "") -> dict:
            """Build one step in the OpenTelemetry format that Langfuse reads."""
            attributes = {"langfuse.session.id": trace.session_id, "langfuse.trace.name": f"cv-{trace.path}", **attributes}
            return {
                "traceId": trace_id,
                "spanId": secrets.token_hex(8) if parent else root_id,
                "parentSpanId": parent,
                "name": name,
                "kind": 1,
                "startTimeUnixNano": str(int(start * 1e9)),
                "endTimeUnixNano": str(int(end * 1e9)),
                "attributes": [{"key": key, "value": {"stringValue": str(value)}} for key, value in attributes.items()],
                "status": {"code": 2, "message": error} if error else {"code": 1},
            }

        first = min((s.started for s in trace.steps), default=now)
        spans = [span(f"cv-{trace.path}", first, now, {"langfuse.observation.type": "span"})]
        for s in trace.steps:
            attributes = {"langfuse.observation.type": "generation" if s.model else "span"}
            if s.model:
                attributes["langfuse.observation.model.name"] = s.model
                attributes["langfuse.observation.usage_details"] = json.dumps({"input": s.input_tokens, "output": s.output_tokens})
                attributes["langfuse.observation.cost_details"] = json.dumps({"total": round(s.cost, 6)})
            spans.append(span(s.agent, s.started, s.started + s.latency_ms / 1000, attributes, root_id, s.error))
        service = {"attributes": [{"key": "service.name", "value": {"stringValue": "ai-cv-builder"}}]}
        return {"resourceSpans": [{"resource": service, "scopeSpans": [{"scope": {"name": "cv_builder"}, "spans": spans}]}]}

    async def send(self, trace: Trace) -> None:
        """Send one trace. Does nothing until the Langfuse keys are set."""
        if not self.enabled or not trace.steps:
            return
        payload = self.build_payload(trace)  # built once: the same ids stop a repeat from counting twice
        async with httpx.AsyncClient(timeout=self.settings.langfuse_timeout_seconds, transport=self.transport) as http:
            for attempts_left in range(self.settings.langfuse_max_retries, -1, -1):
                try:
                    response = await http.post(self.url, headers=self.headers, json=payload)
                except httpx.TransportError:  # includes timeouts
                    if not attempts_left:
                        raise
                else:
                    busy = response.status_code == 429 or response.status_code >= 500
                    if not busy or not attempts_left:  # a wrong key will not fix itself, so it is not repeated
                        response.raise_for_status()
                        return
                await asyncio.sleep(0.5)
