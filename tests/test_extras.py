"""Everything a user can do after the CV is written."""

import io
import json

import pytest
from docx import Document
from pypdf import PdfReader

from app.rendering.export import iso_date
from app.rendering.templates import TEMPLATES, brightness, recolor
from app.schemas import DraftLine, InterviewPrepDraft, OutreachDraft


@pytest.fixture
def done(flow, cv_file):
    """A session with a finished CV."""
    flow.start(cv=cv_file)
    flow.answer(action="finish")
    profile = flow.state["profile"]
    profile["languages"] = [{"name": "German", "level": "B2"}, {"name": "English", "level": "Native"}]
    assert flow.call("PUT", "/profile", json={"profile": profile}).status_code == 200
    assert flow.call("POST", "/generate").status_code == 201
    return flow


def pdf_text(content: bytes) -> str:
    return " ".join(" ".join(p.extract_text() for p in PdfReader(io.BytesIO(content)).pages).split())


def test_languages_are_printed_and_never_sent_to_the_model(done, llm):
    for template in ("classic", "europass", "atlas"):
        assert "German (B2)" in pdf_text(done.call("GET", f"/files/pdf?template={template}").content)
    profile = done.call("GET").json()["profile"]
    profile["languages"] = [{"name": "German", "level": "fluent"}]
    assert done.call("PUT", "/profile", json={"profile": profile}).status_code == 422


def test_interview_prep_and_outreach(done):
    assert done.call("POST", "/interview-prep").status_code == 201
    result = done.call("POST", "/outreach").json()
    assert result["outreach"]["headline"] and result["outreach"]["message"].startswith("I am applying")
    assert len(result["interview_prep"]) >= 3  # the first extra is still there
    for question in result["interview_prep"]:
        assert all(p["fact_ids"] for p in question["points"])
        assert question["kind"] != "gap" or not question["points"]
    assert done.call("GET").json()["stage"] == "completed"


def test_invented_claims_in_the_extras_are_removed(done, llm):
    lie = DraftLine(text="I cut cloud costs by 45% with Kubernetes", fact_ids=["F1"])
    llm._InterviewPrepDraft = lambda _: InterviewPrepDraft(questions=[{"question": "What are you proud of?", "points": [lie]}]).model_dump()
    llm._OutreachDraft = lambda _: OutreachDraft(headline=lie, about=[lie], message=[DraftLine(text="Thank you for your time.")]).model_dump()
    assert done.call("POST", "/interview-prep").json()["interview_prep"][0]["points"] == []
    assert done.call("POST", "/outreach").json()["outreach"] == {"headline": "", "about": "", "message": "Thank you for your time."}


def test_extras_need_a_finished_cv(flow):
    flow.start()
    for method, path in (("POST", "/interview-prep"), ("POST", "/outreach"), ("POST", "/reopen"), ("GET", "/cover-letter/pdf")):
        assert flow.call(method, path).status_code == 409
    assert flow.call("PUT", "/lines", json={"before": "x", "after": "y"}).status_code == 409


def test_a_failed_extra_does_not_block_another(done, llm):
    from app.errors import ServiceUnavailable

    good = llm._CoverLetterDraft

    def fail(_):
        raise ServiceUnavailable("down")

    llm._CoverLetterDraft = fail
    assert done.call("POST", "/cover-letter").status_code == 503
    assert done.call("GET").json()["stage"] == "completed"
    result = done.call("POST", "/interview-prep").json()
    assert result["interview_prep"] and not result["cover_letter"]  # the coach ran, not the failed letter
    llm._CoverLetterDraft = good
    assert done.call("POST", "/cover-letter").json()["cover_letter"]


def test_editing_and_removing_a_line(done):
    line = "Maintained Python scripts for reporting"
    result = done.call("PUT", "/lines", json={"before": line, "after": "Maintained 12 Python scripts for reporting"}).json()
    edited = [b for s in result["document"]["sections"] for e in s["entries"] for b in e["bullets"] if b["edited"]]
    assert len(edited) == 1 and "12" in edited[0]["warning"]  # allowed, but the user is told that no fact holds this number
    assert "12 Python scripts" in pdf_text(done.call("GET", "/files/pdf").content)
    result = done.call("PUT", "/lines", json={"before": edited[0]["text"], "after": ""}).json()
    assert "Python scripts" not in json.dumps(result["document"])
    before = result["ats_after"]["score"]
    assert done.call("PUT", "/lines", json={"before": "PostgreSQL", "after": ""}).json()["ats_after"]["score"] < before
    assert done.call("PUT", "/lines", json={"before": line, "after": "again"}).status_code == 400
    assert done.call("PUT", "/lines", json={"before": "Python", "after": "Married, two children"}).status_code == 400


def test_reopen_change_a_fact_and_generate_again(done):
    done.call("POST", "/cover-letter")
    state = done.call("POST", "/reopen").json()
    assert state["stage"] == "review" and done.call("GET", "/report").status_code == 409
    state["profile"]["experiences"][0]["title"] = "Lead Developer"
    state["profile"]["contact"]["phone"] = "+44 1111 222333"
    assert done.call("PUT", "/profile", json={"profile": state["profile"]}).status_code == 200
    result = done.call("POST", "/generate").json()
    assert "Lead Developer" in json.dumps(result["document"]) and result["document"]["contact"]["phone"] == "+44 1111 222333"
    assert result["cover_letter"] == []  # the old letter did not know about the change
    assert done.call("POST", "/cover-letter").status_code == 201


def test_letter_files_and_exports(done):
    done.call("POST", "/cover-letter")
    letter = pdf_text(done.call("GET", "/cover-letter/pdf?template=atlas&accent=ffee00").content)
    assert "Dear Hiring Manager," in letter and "Maya Torres" in letter and "I am applying" in letter
    word = " ".join(p.text for p in Document(io.BytesIO(done.call("GET", "/cover-letter/docx").content)).paragraphs)
    assert "Kind regards," in word and "Maya Torres" in word
    text = done.call("GET", "/files/txt").content.decode()
    assert "WORK EXPERIENCE" in text and "- Built a FastAPI service" in text and "German (B2)" in text
    resume = done.call("GET", "/files/json").json()
    assert resume["work"][0]["startDate"] == "2021-03" and "endDate" not in resume["work"][0]  # "Present" has no end date
    assert resume["languages"][0] == {"language": "German", "fluency": "B2"}


def test_dates_for_json_resume():
    assert [iso_date(x) for x in ("Mar 2021", "2019", "September 2020", "Present", "")] == ["2021-03", "2019", "2020-09", "", ""]


@pytest.mark.parametrize("accent", ["#ffff00", "#ffffff", "#7a3cff", "#000000"])
def test_own_colors_stay_readable(accent):
    for look in TEMPLATES.values():
        mine = recolor(look, accent)
        assert 1.05 / (brightness(mine.accent) + 0.05) >= 4.5
        assert bool(mine.panel) == bool(look.panel)


def test_own_color_through_the_api(done):
    assert done.call("GET", "/preview?template=atlas&accent=7a3cff").content != done.call("GET", "/preview?template=atlas").content
    assert done.call("GET", "/files/pdf?accent=red").status_code == 422
