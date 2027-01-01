"""The only place that talks to an AI provider. Returns checked Pydantic objects, never free text."""

import asyncio
import json
import logging
import re
import time
from typing import Protocol, TypeVar

import httpx2 as httpx
from pydantic import BaseModel, ValidationError

from app.config import PROVIDERS, Settings
from app.errors import ServiceUnavailable
from app.guardrails import as_data
from app.observability.tracing import record_usage

log = logging.getLogger("cv_builder")
Model = TypeVar("Model", bound=BaseModel)


class LLMClient(Protocol):
    """What an agent needs from a model. The real client and the fake one both match this."""

    async def complete(self, system: str, payload: dict, output: type[Model], tier: str) -> Model:
        """Return an object of the output type."""
        ...


def build_messages(system: str, payload: dict, output: type[BaseModel]) -> list[dict]:
    """Put our rules in the system message and all user content, tagged as data, in the user message."""
    schema = json.dumps(output.model_json_schema(), separators=(",", ":"))
    system = f"{system}\n\nReply with one JSON object only. It must match this JSON schema:\n{schema}"
    parts = []
    for label, value in payload.items():
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        parts.append(as_data(label, text))
    return [{"role": "system", "content": system}, {"role": "user", "content": "\n\n".join(parts)}]


def parse_json(text: str, output: type[Model]) -> Model:
    """Validate the reply. Some models wrap JSON in a code fence, so cut to the outer braces."""
    start, end = text.find("{"), text.rfind("}")
    return output.model_validate_json(text[start : end + 1] if start >= 0 else text)


def wanted_wait(response: httpx.Response) -> float:
    """The seconds the provider asks us to wait: a standard header, or "retryDelay" in Gemini's reply."""
    header = response.headers.get("retry-after", "")
    found = re.search(r'"retryDelay":\s*"([\d.]+)s"', response.text)
    return float(header) if header.isdigit() else float(found[1]) if found else 0.0


class HTTPLLMClient:
    """Client for any provider with an OpenAI-style chat endpoint (DeepSeek and Gemini both have one)."""

    def __init__(self, settings: Settings, *, provider: str = "", api_key: str = "", transport: httpx.AsyncBaseTransport | None = None) -> None:
        """Choose the provider and open one shared connection pool. Tests pass their own transport."""
        self.settings = settings
        self.provider = PROVIDERS[provider] if provider else settings.provider  # raises early if misspelled
        self.api_key = api_key or settings.llm_api_key
        self.skip_strong_until = 0.0  # set when the strong model is overloaded
        self.http = httpx.AsyncClient(timeout=settings.llm_timeout_seconds, transport=transport)

    async def complete(self, system: str, payload: dict, output: type[Model], tier: str) -> Model:
        """Ask for JSON and validate it. If it is invalid, show the model its mistake and try once more."""
        messages = build_messages(system, payload, output)
        for attempt in range(2):
            text = await self._call_tier(messages, tier)
            try:
                return parse_json(text, output)
            except ValidationError as error:
                log.warning("invalid model output for %s, attempt %d", output.__name__, attempt + 1)
                # List only where and why it failed. The bad values may contain CV text.
                problems = [{"where": e["loc"], "problem": e["msg"]} for e in error.errors()[:5]]
                messages = messages + [
                    {"role": "assistant", "content": text or "(empty)"},
                    {"role": "user", "content": f"That JSON was invalid: {json.dumps(problems, default=str)}. Send the corrected JSON object only."},
                ]
        raise ServiceUnavailable("The AI model returned an unusable answer. Please try again.", code="ai_bad_output")

    async def _call_tier(self, messages: list[dict], tier: str) -> str:
        """Use the model for this tier. If "strong" stays overloaded, let "fast" finish the step."""
        if tier != "strong" or not self.settings.llm_fallback:
            return await self._call(messages, self.provider[tier], self.settings.llm_max_retries, self.settings.llm_timeout_seconds)
        if time.monotonic() >= self.skip_strong_until:
            try:
                return await self._call(messages, self.provider["strong"], 1, self.settings.llm_strong_timeout_seconds)
            except ServiceUnavailable as error:
                if error.code not in ("ai_no_answer", "ai_daily_limit"):  # a wrong key would fail in the same way again
                    raise
                self.skip_strong_until = time.monotonic() + self.settings.llm_strong_pause_seconds
                log.warning("%s is not answering, using %s for a while", self.provider["strong"], self.provider["fast"])
        return await self._call(messages, self.provider["fast"], self.settings.llm_max_retries, self.settings.llm_timeout_seconds)

    async def _call(self, messages: list[dict], model: str, retries: int, timeout: float) -> str:
        """Send one request, retrying timeouts, rate limits and server errors with growing waits."""
        if not self.api_key:
            raise ServiceUnavailable("The AI model key is missing. Set LLM_API_KEY.", code="ai_not_configured")
        body = {
            "model": model,
            "messages": messages,
            "response_format": {"type": "json_object"},
            "max_tokens": 16000,  # a cut-off reply would be invalid JSON
            "temperature": 0.2,  # low, because we want faithful wording more than variety
            **self.provider["extra_body"],
        }
        url = self.provider["base_url"] + "/chat/completions"
        wait = 0.0
        for attempt in range(retries + 1):
            if attempt:
                await asyncio.sleep(max(2.0**attempt, wait))  # 2 seconds, then 4, or as long as the provider asks
            wait = 0.0
            try:
                response = await self.http.post(url, headers={"Authorization": f"Bearer {self.api_key}"}, json=body, timeout=timeout)
            except httpx.TransportError as error:  # includes timeouts
                log.warning("model call failed: %s", type(error).__name__)
                continue
            if response.status_code == 429 or response.status_code >= 500:
                log.warning("model call failed: HTTP %d", response.status_code)
                wait = wanted_wait(response)
                if wait > 3600:  # the allowance for today is used up, so trying again is pointless
                    raise ServiceUnavailable("The AI model has reached its daily limit. Please try again tomorrow.", code="ai_daily_limit")
                wait = min(wait, self.settings.llm_max_wait_seconds)
                continue
            if response.status_code >= 400:  # a wrong key or model name will not fix itself
                raise ServiceUnavailable(f"The AI provider refused the request (HTTP {response.status_code}). Check the key and model.", code="ai_refused")
            try:
                data = response.json()
                usage = data.get("usage") or {}
                record_usage(model, usage.get("prompt_tokens") or 0, usage.get("completion_tokens") or 0)
                return data["choices"][0]["message"].get("content") or ""
            except (ValueError, LookupError, TypeError, AttributeError):
                log.warning("model reply without an answer")  # e.g. no "choices", when a provider blocks its own reply
                return ""  # an invalid answer, so complete() asks once more
        raise ServiceUnavailable("The AI model is not responding. Your progress is saved, so please try again.", code="ai_no_answer")

    async def close(self) -> None:
        """Close open connections when the app stops."""
        await self.http.aclose()


def create_client(settings: Settings) -> LLMClient:
    """Pick the real or the fake client from the settings."""
    if settings.llm_provider == "fake":
        from app.llm.fake import FakeLLM  # imported here so production never loads it

        return FakeLLM(plant_fabrication=settings.fake_plant_fabrication)
    return HTTPLLMClient(settings)
