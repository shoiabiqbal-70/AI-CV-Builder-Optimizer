"""Shared fixtures. Every test runs offline with the fake model and its own temporary database."""

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.llm.fake import FakeLLM
from app.main import create_app
from tests.helpers import CV, JOB, make_docx

API = "/api/v1/sessions"


@pytest.fixture
def settings(tmp_path) -> Settings:
    """Settings that never touch the real database or a paid model."""
    return Settings(llm_provider="fake", sqlite_path=str(tmp_path / "app.db"), sessions_per_hour=1000, requests_per_minute=1000)


@pytest.fixture
def llm() -> FakeLLM:
    """The rule-based model."""
    return FakeLLM()


@pytest.fixture
def client(settings, llm):
    """A running app."""
    with TestClient(create_app(settings, llm)) as test_client:
        yield test_client


class Flow:
    """Drives one session through the API, so tests read like a user's steps."""

    def __init__(self, client: TestClient):
        self.client, self.id, self.headers, self.state = client, "", {}, {}

    def start(self, job: str = JOB, cv: bytes | None = None, name: str = "cv.docx"):
        """Start Path A, or Path B when a CV is given."""
        files = {"cv_file": (name, cv)} if cv is not None else None
        response = self.client.post(API, data={"job_description": job}, files=files)
        if response.status_code == 201:
            self.state = response.json()
            self.id, self.headers = self.state["session_id"], {"X-Session-Token": self.state["token"]}
        return response

    def call(self, method: str, path: str = "", **kwargs):
        """Send a request for this session."""
        return self.client.request(method, f"{API}/{self.id}{path}", headers=self.headers, **kwargs)

    def answer(self, text: str = "", action: str = "answer"):
        """Send one interview turn."""
        response = self.call("POST", "/answers", json={"action": action, "answer": text})
        if response.status_code == 200:
            self.state = response.json()
        return response

    def answer_until_review(self, text: str = "I used it for two years at work", limit: int = 30) -> int:
        """Give the same answer until the interview ends. Returns how many turns it took."""
        for turn in range(limit):
            if self.state["stage"] != "interview":
                return turn
            assert self.answer(text).status_code == 200
        raise AssertionError("The interview did not stop.")


@pytest.fixture
def flow(client) -> Flow:
    """A helper for one session."""
    return Flow(client)


@pytest.fixture
def cv_file() -> bytes:
    """The sample CV as a DOCX file."""
    return make_docx(CV)
