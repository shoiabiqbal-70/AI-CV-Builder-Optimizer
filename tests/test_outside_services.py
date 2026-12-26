"""The database and Langfuse are outside services too: they get a time limit and a limited number of retries."""

import asyncio

import httpx2 as httpx
import psycopg
import pytest

from app.config import Settings
from app.errors import ServiceUnavailable
from app.observability.tracing import LangfuseExporter, start_trace, step
from app.storage.store import Store

ONLINE = Settings(database_url="postgresql://db.example.com/app")
TRACED = Settings(langfuse_secret_key="test-key", langfuse_project_id="p1")


class FakeConnection:
    """Records the SQL it is given."""

    def __init__(self):
        self.statements = []

    def execute(self, sql, values=()):
        self.statements.append(sql)


@pytest.fixture
def waits(monkeypatch) -> list[float]:
    """Do not really wait between database tries, but remember how long we would have."""
    waited = []
    monkeypatch.setattr("app.storage.store.time.sleep", waited.append)
    return waited


def test_database_connection_is_tried_again_with_a_time_limit(monkeypatch, waits):
    calls, connection = [], FakeConnection()

    def connect(url, **options):
        calls.append(options)
        if len(calls) < 3:
            raise psycopg.OperationalError("server db.example.com is asleep")
        return connection

    monkeypatch.setattr(psycopg, "connect", connect)
    assert Store(ONLINE)._connect() is connection
    assert calls == [{"connect_timeout": 10}] * 3 and waits == [1, 2]
    assert connection.statements == ["SET LOCAL statement_timeout = '15s'"]  # a slow query is stopped too


def test_database_that_stays_away_gives_a_clear_error(monkeypatch, waits, caplog):
    def connect(url, **options):
        raise psycopg.OperationalError("password of db.example.com refused")

    monkeypatch.setattr(psycopg, "connect", connect)
    with pytest.raises(ServiceUnavailable) as error:
        Store(ONLINE)._connect()
    assert error.value.status == 503 and error.value.code == "storage_unavailable" and len(waits) == 2
    assert "db.example.com" not in caplog.text + error.value.message  # neither the log nor the user sees the address


def send_to_langfuse(*replies) -> list[bytes]:
    """Send one trace to a Langfuse that answers with these status codes or errors. Returns what it received."""
    left, received = list(replies), []

    def handler(request: httpx.Request) -> httpx.Response:
        received.append(request.content)
        reply = left.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return httpx.Response(reply)

    async def run() -> None:
        async with start_trace("s1", "build", LangfuseExporter(TRACED, httpx.MockTransport(handler)).send), step("Writer"):
            pass

    asyncio.run(run())  # a failure here would reach the user, so it must never raise
    return received


def test_practice_runs_are_never_sent_to_langfuse():
    assert LangfuseExporter(TRACED).enabled
    assert not LangfuseExporter(TRACED.model_copy(update={"llm_provider": "fake"})).enabled


def test_langfuse_is_tried_again_with_the_same_trace():
    for first_reply in (503, 429, httpx.ConnectTimeout("too slow")):
        received = send_to_langfuse(first_reply, 200)
        assert len(received) == 2 and received[0] == received[1]  # the same ids, so nothing is counted twice


def test_langfuse_failures_stop_and_never_reach_the_user():
    assert len(send_to_langfuse(200)) == 1
    assert len(send_to_langfuse(401)) == 1  # a wrong key is not repeated
    assert len(send_to_langfuse(503, 503)) == 2
    assert len(send_to_langfuse(httpx.ReadTimeout("slow"), httpx.ReadTimeout("slow"))) == 2
