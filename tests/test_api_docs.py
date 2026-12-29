"""The API documentation: every endpoint is described and shows an example that is really valid."""

import pytest
from pydantic import TypeAdapter

from app.api import examples
from app.api.account_routes import router as account_router
from app.api.routes import router
from app.main import app
from app.schemas import AnswerRequest, ErrorResponse, JobLink, LineEdit, NewAccount, ProfileUpdate

ROUTES = {(method, route.path): route for route in [*router.routes, *account_router.routes] for method in route.methods}
OPERATIONS = [(method.upper(), path, details) for path, methods in app.openapi()["paths"].items() for method, details in methods.items()]


@pytest.mark.parametrize(("method", "path", "details"), OPERATIONS, ids=[f"{m} {p}" for m, p, _ in OPERATIONS])
def test_every_endpoint_is_documented_with_valid_examples(method, path, details):
    assert details["summary"] and details["description"]
    model = ROUTES[method, path].response_model
    for status, response in details["responses"].items():
        content = response.get("content", {})
        example = content.get("application/json", {}).get("example")
        if status[0] == "2" and status != "204":
            if example is None:  # a file download shows its file types instead
                assert content and all(c["schema"].get("format") == "binary" for c in content.values())
            elif model:
                TypeAdapter(model).validate_python(example)
        elif example:
            ErrorResponse(**example)


def test_example_requests_are_valid():
    for group, model in ((examples.ANSWERS, AnswerRequest), (examples.PROFILES, ProfileUpdate), (examples.LINE_EDITS, LineEdit), (examples.JOB_LINKS, JobLink), (examples.CREDENTIALS, NewAccount)):
        for example in group.values():
            model.model_validate(example["value"])


def test_example_score_adds_up():
    for report in (examples.RESULT["ats_before"], examples.RESULT["ats_after"]):
        assert sum(report["parts"].values()) == report["score"]


def test_example_job_text_starts_a_session(flow):
    assert flow.start(job=examples.JOB_TEXT).status_code == 201
