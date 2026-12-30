"""Accounts: safe passwords, tokens that cannot be forged, and CVs that only their owner can open."""

import base64
import json
import sqlite3
import time

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.accounts import hash_password, password_matches
from tests.helpers import JOB

API = "/api/v1"
PASSWORD = "three-quiet-green-birds"
SECRET = "a-secret-that-is-only-used-in-tests-0123456789"


@pytest.fixture
def settings(tmp_path) -> Settings:
    """Room for many logins, and a fixed secret so that tests can sign tokens too."""
    return Settings(llm_provider="fake", sqlite_path=str(tmp_path / "app.db"), sessions_per_hour=1000, requests_per_minute=1000, logins_per_quarter_hour=1000, jwt_secret=SECRET)


def sign_up(client, email="maya@example.com"):
    """Create an account and return the header that proves it."""
    response = client.post(f"{API}/account", json={"email": email, "password": PASSWORD})
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def start(client, headers=None):
    return client.post(f"{API}/sessions", data={"job_description": JOB}, headers=headers or {}).json()


def test_password_is_stored_only_as_a_salted_hash(client, settings):
    sign_up(client)
    row = sqlite3.connect(settings.sqlite_path).execute("SELECT email, password_hash FROM users").fetchone()
    assert row[0] == "maya@example.com" and PASSWORD not in row[1]
    assert hash_password(PASSWORD) != hash_password(PASSWORD)  # each has its own salt
    assert password_matches(PASSWORD, row[1]) and not password_matches(PASSWORD + "x", row[1])


def test_sign_in(client):
    sign_up(client)
    good = client.post(f"{API}/account/login", json={"email": " Maya@Example.com ", "password": PASSWORD})
    assert good.status_code == 200 and good.json()["token_type"] == "bearer"
    headers = {"Authorization": f"Bearer {good.json()['access_token']}"}
    assert client.get(f"{API}/account", headers=headers).json() == {"email": "maya@example.com"}
    wrong = [client.post(f"{API}/account/login", json={"email": e, "password": p}).json() for e, p in (("maya@example.com", "not-the-password"), ("nobody@example.com", PASSWORD))]
    assert {(w["code"], w["message"]) for w in wrong} == {("wrong_login", "The email or the password is wrong.")}  # they look the same


def test_sign_up_problems(client):
    sign_up(client)
    cases = [("MAYA@example.com", PASSWORD, 409), ("not-an-email", PASSWORD, 400), ("a@b@example.com", PASSWORD, 400), ("x@example.com", "short", 422), ("longname@example.com", "longname@example.com", 400)]
    for email, password, status in cases:
        response = client.post(f"{API}/account", json={"email": email, "password": password})
        assert response.status_code == status and password not in response.text


def forged(**changes) -> str:
    claims = {"sub": "someone", "iat": int(time.time()), "exp": int(time.time()) + 60, **changes}
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, SECRET, algorithm="HS256")


def test_false_tokens_are_refused(client):
    good = sign_up(client)["Authorization"][7:]
    header, body, signature = good.split(".")
    part = lambda value: base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")
    bad = {
        "unsigned": f"{part({'alg': 'none', 'typ': 'JWT'})}.{body}.",
        "other user": f"{header}.{part({'sub': 'other', 'iat': 1, 'exp': 9999999999})}.{signature}",
        "other secret": jwt.encode({"sub": "x", "iat": 1, "exp": 9999999999}, "another-secret-of-more-than-32-characters", algorithm="HS256"),
        "out of date": forged(exp=int(time.time()) - 1),
        "no end": forged(exp=None),
        "no user": forged(sub=None),
        "nonsense": "abc",
    }
    for name, token in bad.items():
        for method, path in (("GET", "/account"), ("GET", "/account/sessions"), ("POST", "/sessions")):
            assert client.request(method, f"{API}{path}", headers={"Authorization": f"Bearer {token}"}).status_code == 401, name
    assert client.get(f"{API}/account").json()["code"] == "not_signed_in"  # and no token at all


ROUTES = [("GET", ""), ("GET", "/report"), ("GET", "/files"), ("GET", "/files/pdf"), ("GET", "/activity"), ("GET", "/photo"), ("GET", "/preview"), ("POST", "/generate"), ("PUT", "/owner"), ("DELETE", "")]


def test_only_the_owner_can_see_download_and_delete(client):
    maya, omar = sign_up(client), sign_up(client, "omar@example.com")
    session = start(client, maya)
    at, token = f"{API}/sessions/{session['session_id']}", {"X-Session-Token": session["token"]}
    for method, path in ROUTES:
        for headers in ({}, omar, token, {**omar, **token}):  # the session token alone no longer opens it
            assert client.request(method, at + path, headers=headers).status_code in ((401, 404) if path == "/owner" else (404,)), (method, path)
    assert client.get(f"{API}/account/sessions", headers=omar).json() == []
    assert client.get(at, headers=maya).status_code == 200
    assert client.delete(at, headers=maya).status_code == 204
    assert client.get(f"{API}/account/sessions", headers=maya).json() == []


def test_owner_can_finish_and_download_a_cv(client):
    maya = sign_up(client)
    at = f"{API}/sessions/{start(client, maya)['session_id']}"
    state = client.post(f"{at}/answers", headers=maya, json={"action": "answer", "answer": "I used Python and FastAPI at Northwind Labs for two years"}).json()
    if state["stage"] == "interview":
        state = client.post(f"{at}/answers", headers=maya, json={"action": "finish"}).json()
    profile = {**state["profile"], "contact": {"name": "Maya Torres", "email": "maya@example.com"}}
    assert client.put(f"{at}/profile", headers=maya, json={"profile": profile}).status_code == 200
    assert client.post(f"{at}/generate", headers=maya).status_code == 201
    assert client.get(f"{at}/files/pdf", headers=maya).content.startswith(b"%PDF")


def test_guest_saves_a_cv_to_a_new_account(client):
    session = start(client)
    at, token = f"{API}/sessions/{session['session_id']}", {"X-Session-Token": session["token"]}
    assert client.put(f"{at}/owner", headers=token).status_code == 401  # a guest has no account to save it to
    maya, omar = sign_up(client), sign_up(client, "omar@example.com")
    assert client.put(f"{at}/owner", headers=omar).status_code == 404  # knowing the id is not enough
    assert client.put(f"{at}/owner", headers={**maya, **token}).status_code == 204
    assert client.put(f"{at}/owner", headers=maya).status_code == 204  # a second click does no harm
    assert client.get(at, headers=token).status_code == 404 and client.get(at, headers=maya).status_code == 200
    saved = client.get(f"{API}/account/sessions", headers=maya).json()
    assert len(saved) == 1 and saved[0]["title"] == session["job"]["title"]
    assert 29 < (saved[0]["expires_at"] - time.time()) / 86400 <= 30  # kept for 30 days, not 24 hours


def test_deleting_the_account_deletes_its_cvs(client, settings):
    maya, omar = sign_up(client), sign_up(client, "omar@example.com")
    start(client, maya), start(client, maya), start(client, omar)
    assert client.delete(f"{API}/account", headers=maya).status_code == 204
    database = sqlite3.connect(settings.sqlite_path)
    count = lambda table: database.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    assert (count("users"), count("sessions"), count("session_owners")) == (1, 1, 1)
    assert client.get(f"{API}/account", headers=maya).status_code == 401  # the token is still signed, but nobody is behind it
    assert client.post(f"{API}/sessions", data={"job_description": JOB}, headers=maya).status_code == 401
    assert client.delete(f"{API}/account", headers=maya).status_code == 401


def test_guessing_passwords_is_limited(client):
    sign_up(client)
    client.app.state.login_limiter.limit = 3
    codes = [client.post(f"{API}/account/login", json={"email": "maya@example.com", "password": "guess"}).status_code for _ in range(4)]
    assert codes[-1] == 429 and 401 in codes


def test_login_survives_a_restart_only_with_a_fixed_secret(settings, llm):
    with TestClient(create_app(settings, llm)) as first:
        maya = sign_up(first)
        session = start(first, maya)["session_id"]
    with TestClient(create_app(settings, llm)) as second:
        assert second.get(f"{API}/sessions/{session}", headers=maya).status_code == 200
    with TestClient(create_app(settings.model_copy(update={"jwt_secret": ""}), llm)) as third:
        assert third.get(f"{API}/account", headers=maya).status_code == 401


def test_a_short_secret_stops_the_start(settings, llm):
    with pytest.raises(ValueError, match="32 characters"), TestClient(create_app(settings.model_copy(update={"jwt_secret": "short"}), llm)):
        pass


def test_passwords_and_emails_stay_out_of_the_log(client, caplog):
    maya = sign_up(client)
    client.post(f"{API}/account/login", json={"email": "maya@example.com", "password": "wrong-password"})
    start(client, maya)
    assert not any(secret in caplog.text for secret in (PASSWORD, "wrong-password", "maya@example.com", maya["Authorization"][7:]))
