"""Every error returns the right status code and the same JSON shape."""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.llm.fake import FakeLLM
from app.main import create_app
from tests.conftest import API, Flow
from tests.helpers import CV, JOB, make_docx, make_pdf


def assert_error(response, status, code):
    """Check the status and the shared error shape."""
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"code", "message", "request_id"}
    assert body["code"] == code and body["message"] and body["request_id"] == response.headers["X-Request-ID"]


@pytest.mark.parametrize(
    ("job", "code"),
    [("", "empty_job"), ("Once upon a time there was a small fox. " * 10, "not_a_job"), ("Python developer job", "not_a_job"), (JOB + "x" * 16_000, "job_too_long")],
)
def test_400_bad_job_description(flow, job, code):
    assert_error(flow.start(job=job), 400, code)


def test_400_cv_without_text(flow):
    assert_error(flow.start(cv=make_pdf(""), name="scan.pdf"), 400, "no_text")
    assert_error(flow.start(cv=b""), 400, "empty_file")
    assert_error(flow.start(cv=b"%PDF-1.7 broken", name="cv.pdf"), 400, "unreadable_file")
    assert_error(flow.start(cv=make_pdf(CV, pages=11), name="cv.pdf"), 400, "too_many_pages")


def test_400_bad_answers(flow):
    flow.start()
    assert_error(flow.answer("   "), 400, "empty_answer")
    assert_error(flow.answer("a" * 2001), 400, "answer_too_long")


def test_404_unknown_session_wrong_token_and_after_delete(flow, client):
    assert_error(client.get(f"{API}/nope"), 404, "not_found")
    flow.start()
    assert_error(client.get(f"{API}/{flow.id}", headers={"X-Session-Token": "wrong"}), 404, "not_found")
    assert flow.call("DELETE").status_code == 204
    assert_error(flow.call("GET"), 404, "not_found")


def test_409_wrong_stage(flow):
    flow.start()
    assert_error(flow.call("POST", "/generate"), 409, "interview_not_finished")
    assert_error(flow.call("GET", "/files/pdf"), 409, "not_generated")
    assert_error(flow.call("PUT", "/profile", json={"profile": flow.state["profile"]}), 409, "wrong_stage")
    flow.answer(action="finish")
    assert_error(flow.answer("hello there"), 409, "wrong_stage")
    assert_error(flow.call("POST", "/generate"), 409, "empty_profile")  # nothing to write about


def test_409_generate_twice(flow, cv_file):
    flow.start(cv=cv_file)
    flow.answer(action="finish")
    assert flow.call("POST", "/generate").status_code == 201
    assert_error(flow.call("POST", "/generate"), 409, "already_generated")


def test_413_file_too_large(flow):
    assert_error(flow.start(cv=b"%PDF-" + b"0" * (5 * 1024 * 1024 + 1), name="cv.pdf"), 413, "file_too_large")


def test_415_type_is_read_from_the_content_not_the_name(flow):
    assert_error(flow.start(cv=b"\x89PNG\r\n\x1a\n" + b"0" * 500, name="cv.pdf"), 415, "unsupported_file")
    assert_error(flow.start(cv=b"{\\rtf1 just some text " * 50, name="cv.txt"), 415, "unsupported_file")
    assert_error(flow.start(cv="Résumé with old Windows letters ".encode("cp1252") * 50, name="cv.txt"), 415, "unsupported_file")


def test_422_invalid_data(flow):
    flow.start()
    assert_error(flow.call("POST", "/answers", json={"action": "dance"}), 422, "invalid_request")
    flow.answer(action="finish")
    profile = flow.state["profile"]
    profile["experiences"].append({"employer": "", "title": "Developer", "source": {"type": "user_edit", "location": ""}})
    assert_error(flow.call("PUT", "/profile", json={"profile": profile}), 422, "invalid_request")


def test_429_rate_limit(settings):
    settings.requests_per_minute = 3
    with TestClient(create_app(settings, FakeLLM())) as client:
        codes = [client.get(f"{API}/nope").status_code for _ in range(5)]
        assert codes == [404, 404, 404, 429, 429]
        assert client.get("/api/v1/health").status_code == 200  # health checks are never limited


def test_429_too_many_sessions(settings):
    settings.sessions_per_hour = 1
    with TestClient(create_app(settings, FakeLLM())) as client:
        assert Flow(client).start().status_code == 201
        assert_error(Flow(client).start(), 429, "rate_limited")


def test_503_when_the_model_is_down(settings):
    from app.errors import ServiceUnavailable

    class DownLLM(FakeLLM):
        async def complete(self, *args):
            raise ServiceUnavailable("The AI model is not responding.")

    with TestClient(create_app(settings, DownLLM())) as client:
        assert_error(Flow(client).start(), 503, "ai_unavailable")


def test_job_description_file(client):
    response = client.post(API, files={"job_file": ("job.docx", make_docx(JOB))})
    assert response.status_code == 201 and response.json()["path"] == "build"
    assert client.post(API, files={"job_file": ("job.txt", JOB.encode())}).status_code == 201


def test_expired_sessions_are_deleted(settings):
    settings.session_ttl_hours = 0
    with TestClient(create_app(settings, FakeLLM())) as client:
        flow = Flow(client)
        flow.start()
        assert flow.call("GET").status_code == 404


def test_metrics_report(flow, client, cv_file):
    flow.start(cv=cv_file)
    report = client.get("/api/v1/metrics").json()
    assert report["by_agent"]["CV Parser"]["steps"] == 1
    assert {"p50_ms", "p95_ms", "input_tokens", "cost_usd", "error_rate"} <= set(report["by_path"]["optimize"])


def test_cost_per_cv_survives_deleting_the_session(flow, client, cv_file, settings):
    flow.start(cv=cv_file)
    assert client.get("/api/v1/metrics").json()["by_path"]["optimize"]["cvs"] == 0
    flow.answer(action="finish")
    flow.call("POST", "/generate")
    before = client.get("/api/v1/metrics").json()["by_path"]["optimize"]
    assert before["cvs"] == 1 and before["cost_per_cv_usd"] is not None
    assert flow.call("DELETE").status_code == 204
    assert client.get("/api/v1/metrics").json()["by_path"]["optimize"] == before
    with sqlite3.connect(settings.sqlite_path) as database:
        names = {row[0] for row in database.execute("SELECT session_id FROM agent_steps")}
    assert len(names) == 1 and flow.id not in names  # the numbers stay together, but the session's id is gone
