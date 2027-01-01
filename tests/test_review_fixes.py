"""Problems found in the final code review: deleting during work, false addresses, slow work and broken replies."""

import asyncio
import io
import threading
import time
import zipfile

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import RateLimiter
from app.api.examples import JOB_TEXT
from app.config import Settings
from app.errors import BadInput, NotFound, RateLimited, ServiceUnavailable
from app.llm.client import HTTPLLMClient
from app.llm.fake import FakeLLM
from app.main import create_app
from app.parsing.files import extract_text
from app.schemas import AnswerRequest, Question
from app.services.session_service import SessionService
from app.storage.checkpoints import open_checkpointer
from app.storage.store import Store
from app.text_match import has_term, skills_in
from tests.helpers import CV, make_docx


class SlowLLM(FakeLLM):
    """Takes a moment for each call once `slow` is set."""

    slow = False

    async def complete(self, *args, **kwargs):
        if self.slow:
            await asyncio.sleep(0.2)
        return await super().complete(*args, **kwargs)


def with_service(settings: Settings, llm: FakeLLM, work) -> None:
    """Run work(service) with a real store and checkpointer."""

    async def run() -> None:
        store = Store(settings)
        await store.setup()
        async with open_checkpointer(settings) as checkpointer:
            await work(SessionService(settings, llm, store, checkpointer))

    asyncio.run(run())


def test_deleting_while_the_cv_is_written_leaves_nothing_behind(settings):
    llm = SlowLLM()

    async def work(service: SessionService) -> None:
        session = await service.create(JOB_TEXT, None, make_docx(CV))
        await service.answer(session.session_id, session.path, AnswerRequest(action="finish"))
        llm.slow = True
        writing = asyncio.create_task(service.generate(session.session_id, session.path))
        await asyncio.sleep(0.1)
        await service.delete(session.session_id)
        await asyncio.gather(writing, return_exceptions=True)
        config = {"configurable": {"thread_id": session.session_id}}
        assert [state async for state in service.checkpointer.alist(config)] == []
        assert session.session_id not in service.locks
        with pytest.raises(NotFound):
            await service.state(session.session_id)

    with_service(settings, llm, work)


def test_a_slow_langfuse_does_not_keep_the_user_waiting(settings):
    async def work(service: SessionService) -> None:
        sent = []

        async def send(trace) -> None:
            await asyncio.sleep(0.5)
            sent.append(trace)
            raise httpx.ReadTimeout("slow")

        service.exporter.send = send
        await service.create(JOB_TEXT, None, None)
        assert not sent  # the answer is ready before Langfuse has replied
        await service.close()
        assert sent and not service.sending  # nothing is lost, and the failure stays out of the way

    with_service(settings, FakeLLM(), work)


def test_reading_files_and_fitting_pages_leave_the_server_free(client, flow, cv_file, monkeypatch):
    main, used = [], []

    def watched(real):
        def call(*args):
            used.append(threading.get_ident())
            return real(*args)

        return call

    async def where() -> int:
        return threading.get_ident()

    main.append(client.portal.call(where))
    monkeypatch.setattr("app.services.session_service.extract_text", watched(extract_text))
    from app.graph import fit_to_pages

    monkeypatch.setattr("app.graph.fit_to_pages", watched(fit_to_pages))
    assert flow.start(cv=cv_file).status_code == 201
    flow.answer(action="finish")
    assert flow.call("POST", "/generate").status_code == 201
    assert len(used) == 2 and main[0] not in used


def test_a_false_address_does_not_get_around_the_rate_limit(settings):
    settings.requests_per_minute = 2
    with TestClient(create_app(settings, FakeLLM())) as client:
        codes = [
            client.get("/api/v1/templates", headers={"CF-Connecting-IP": "198.51.100.7", "X-Forwarded-For": f"203.0.113.{n}"}).status_code for n in range(3)
        ]
        assert codes == [200, 200, 429]
        assert client.get("/api/v1/templates", headers={"CF-Connecting-IP": "198.51.100.8"}).status_code == 200


def test_rate_limiter_forgets_visitors_who_left():
    limiter = RateLimiter(1, 1)
    for n in range(50):
        limiter.check(f"visitor {n}")
    limiter.cleaned -= 2  # pretend that time has passed
    limiter.events = type(limiter.events)(limiter.events.default_factory, {name: type(times)(t - 2 for t in times) for name, times in limiter.events.items()})
    limiter.check("new")
    assert list(limiter.events) == ["new"]
    with pytest.raises(RateLimited):
        limiter.check("new")


@pytest.mark.parametrize("reply", ["not json", "{}", '{"choices": []}', '{"choices": [{"finish_reason": "content_filter"}]}', "[]"])
def test_a_reply_without_an_answer_gives_a_clear_error(reply):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, text=reply)

    client = HTTPLLMClient(Settings(llm_provider="gemini", llm_api_key="test"), transport=httpx.MockTransport(handler))
    with pytest.raises(ServiceUnavailable) as error:
        asyncio.run(client.complete("Ask.", {"a": "b"}, Question, "fast"))
    assert error.value.code == "ai_bad_output" and len(calls) == 2


def test_a_zip_bomb_is_refused_quickly():
    packed = io.BytesIO(make_docx(CV))
    with zipfile.ZipFile(packed, "a", zipfile.ZIP_DEFLATED) as file:
        file.writestr("word/media/big.bin", b"\0" * (51 * 1024 * 1024))
    content = packed.getvalue()
    started = time.perf_counter()
    with pytest.raises(BadInput) as error:
        extract_text(content, Settings())
    assert len(content) < 1024 * 1024 and "too large" in error.value.message and time.perf_counter() - started < 2


def test_skill_names_still_match_whole_words_only():
    assert skills_in("I use C++, C#, Postgres and Git, not Javanese") == ["C++", "C#", "PostgreSQL", "Git"]
    assert skills_in("R and SQL") == ["SQL", "R"] and "R" not in skills_in("r and sql")
    assert has_term("We used k8s daily", "Kubernetes") and has_term("Built ETL jobs", "Pipelines", ["ETL"])
    assert not has_term("anything", "") and not has_term("JavaScript", "Java")
