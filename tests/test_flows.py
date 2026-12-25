"""Both paths from start to finish, routing, loop limits and recovery."""

import io

import pytest
from docx import Document
from pypdf import PdfReader

from app.errors import ServiceUnavailable
from app.llm.fake import FakeLLM
from tests.conftest import Flow
from tests.helpers import CV, make_docx, make_pdf


def test_path_a_end_to_end(flow):
    assert flow.start().status_code == 201
    assert flow.state["path"] == "build" and flow.state["stage"] == "interview"
    flow.answer("I worked as a Backend Developer at Acme Foods from Jan 2020 to Mar 2023.")
    flow.answer("No, that is my only job")  # any earlier jobs?
    flow.answer("I built a Python service with FastAPI for 3 warehouses.")
    flow.answer_until_review()
    profile = flow.state["profile"]
    assert profile["experiences"][0]["employer"] == "Acme Foods"
    assert profile["experiences"][0]["source"]["type"] == "interview"
    result = flow.call("POST", "/generate")
    assert result.status_code == 201
    text = str(result.json()["document"])
    assert "Acme Foods" in text and "Jan 2020 – Mar 2023" in text and "3 warehouses" in text
    assert result.json()["ats_before"] is None and result.json()["change_log"] == []


def test_path_b_end_to_end(flow, cv_file):
    assert flow.start(cv=cv_file).status_code == 201
    assert flow.state["path"] == "optimize"
    status = {g["requirement"]: g["status"] for g in flow.state["gaps"]["items"]}
    assert status["Python"] == "matched" and status["Docker"] == "missing"
    assert "Python" not in flow.state["question"]["text"]  # asks only about what is missing
    assert flow.state["question"]["limit"] == 5
    flow.answer("Yes, I used Docker to package the orders service")
    flow.answer(action="finish")
    assert flow.state["stage"] == "review"
    result = flow.call("POST", "/generate").json()
    assert result["ats_after"]["score"] > result["ats_before"]["score"]
    entries = [e for s in result["document"]["sections"] for e in s["entries"]]
    # Employers, titles, dates and degrees are exactly as in the uploaded CV.
    assert ("Backend Developer", "Northwind Labs", "Mar 2021 – Present") in [(e["heading"], e["subheading"], e["dates"]) for e in entries]
    assert ("BSc Computer Science", "University of Leeds", "2015 – 2018") in [(e["heading"], e["subheading"], e["dates"]) for e in entries]
    assert any(c["type"] == "added" and "Docker" in c["after"] for c in result["change_log"])


def test_router_picks_path_from_input(flow, client, llm, cv_file):
    flow.start()
    assert "Findings" not in llm.calls  # no CV, so the CV Parser never ran
    other = Flow(client)
    other.start(cv=cv_file)
    assert other.state["path"] == "optimize" and "Findings" in llm.calls


@pytest.mark.parametrize("answer", ["ok", "I like the weather joke", "I used it for two years at work", "rather not say"])
def test_interview_always_stops_at_the_limit(flow, answer):
    flow.start()
    turns = flow.answer_until_review(answer)
    assert turns <= 12


def test_vague_answer_gets_one_follow_up(flow):
    flow.start()
    flow.answer("developer job")  # vague
    assert "one detail" in flow.state["question"]["text"]
    flow.answer("developer job")  # still vague, so the interview moves on
    assert "one detail" not in flow.state["question"]["text"]


def test_no_experience_is_accepted_and_related_experience_is_asked(flow, cv_file):
    flow.start(cv=cv_file)
    flow.answer(action="no_experience")
    assert "Docker" in flow.state["profile"]["confirmed_gaps"]
    assert "related" in flow.state["question"]["text"]
    while flow.state["stage"] == "interview":
        flow.answer(action="no_experience")
    result = flow.call("POST", "/generate").json()
    assert "Docker" not in str(result["document"])  # the gap was not filled in
    assert "Docker" in result["match"]["missing_must_haves"]


def test_user_can_finish_early(flow):
    flow.start()
    flow.answer(action="finish")
    assert flow.state["stage"] == "review"


def test_conflicting_dates_are_settled_by_the_user(flow, cv_file):
    flow.start(cv=cv_file)
    flow.answer("I was Backend Developer at Northwind Labs from Mar 2020 to now, using Docker.")
    assert "Mar 2021 and Mar 2020" in flow.state["question"]["text"]
    flow.answer("Mar 2020 is right")
    assert flow.state["profile"]["experiences"][0]["start"] == "Mar 2020"


def test_edits_are_saved_and_marked(flow, cv_file):
    flow.start(cv=cv_file)
    flow.answer(action="finish")
    profile = flow.state["profile"]
    assert profile["contact"]["name"] == "Maya Torres"
    profile["experiences"][1]["title"] = "Software Developer"
    profile["facts"].append({"kind": "skill", "text": "Redis", "source": {"type": "cv", "location": "Skills", "quote": "Redis"}})
    saved = flow.call("PUT", "/profile", json={"profile": profile}).json()["profile"]
    assert saved["experiences"][1]["source"]["type"] == "user_edit"
    assert saved["facts"][-1]["source"]["type"] == "user_edit"  # the browser cannot claim it came from the CV
    assert saved["experiences"][0]["source"]["type"] == "cv"  # untouched rows keep their source
    assert "Software Developer" in str(flow.call("POST", "/generate").json()["document"])


def test_session_resumes_after_the_model_times_out(settings):
    from fastapi.testclient import TestClient

    from app.main import create_app

    class FlakyLLM(FakeLLM):
        down = False

        async def complete(self, system, payload, output, tier):
            if self.down:
                raise ServiceUnavailable("The AI model is not responding.")
            return await super().complete(system, payload, output, tier)

    llm = FlakyLLM()
    with TestClient(create_app(settings, llm)) as client:
        flow = Flow(client)
        flow.start()
        llm.down = True
        failed = flow.answer("I worked as a Developer at Acme Foods from 2020 to 2022.")
        assert failed.status_code == 503
        assert flow.call("GET").json()["stage"] == "reading_answer"
        llm.down = False
        flow.answer("I worked as a Developer at Acme Foods from 2020 to 2022.")
        assert [e["employer"] for e in flow.state["profile"]["experiences"]] == ["Acme Foods"]  # stored once
        assert flow.state["question"]["number"] == 2
        flow.answer(action="finish")
        llm.down = True
        assert flow.call("POST", "/generate").status_code == 503
        assert flow.call("GET").json()["stage"] == "writing"
        llm.down = False
        assert flow.call("POST", "/generate").status_code == 201


def test_session_survives_a_restart(settings):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(settings, FakeLLM())) as client:
        flow = Flow(client)
        flow.start()
    with TestClient(create_app(settings, FakeLLM())) as client:  # a new process with the same database
        flow.client = client
        assert flow.call("GET").json()["stage"] == "interview"
        assert flow.answer("I worked as a Developer at Acme Foods from 2020 to 2022.").status_code == 200


def test_sessions_do_not_mix(client, cv_file):
    first, second = Flow(client), Flow(client)
    first.start()
    second.start(cv=cv_file)
    first.answer("I worked as a Developer at Acme Foods from 2020 to 2022.")
    assert "Acme" not in str(second.call("GET").json())
    assert "Northwind" not in str(first.call("GET").json())


def test_files_open_and_contain_the_sections(flow, cv_file):
    flow.start(cv=cv_file)
    flow.answer(action="finish")
    flow.call("POST", "/generate")
    assert [f["format"] for f in flow.call("GET", "/files").json()] == ["pdf", "docx", "txt", "json"]
    for template in ("classic", "modern"):
        pdf = PdfReader(io.BytesIO(flow.call("GET", f"/files/pdf?template={template}").content))
        word = Document(io.BytesIO(flow.call("GET", f"/files/docx?template={template}").content))
        pdf_text = " ".join(page.extract_text() for page in pdf.pages)
        word_text = " ".join(p.text for p in word.paragraphs)
        for expected in ("Maya Torres", "maya.torres@example.com", "Work Experience", "Skills", "Education", "Northwind Labs", "20,000 orders"):
            assert expected in pdf_text and expected in word_text
        assert len(pdf.pages) <= 2 and not word.tables


def test_pdf_upload_works(flow):
    assert flow.start(cv=make_pdf(CV), name="cv.pdf").status_code == 201
    assert len(flow.state["profile"]["experiences"]) == 2


def test_long_cv_is_cut_to_two_pages(flow):
    jobs = "".join(
        f"Engineer | Company {chr(65 + n)} | 20{10 + n} - 20{11 + n}\n"
        + "".join(f"- Delivered part {k} of a long programme of work for client group {n} with careful planning and review\n" for k in range(2, 8))
        for n in range(9)
    )
    flow.start(cv=make_docx(f"Sam Field\nsam@example.com\nExperience\n{jobs}Skills\nPython, Docker, FastAPI, PostgreSQL\n"))
    flow.answer(action="finish")
    result = flow.call("POST", "/generate").json()
    assert result["ats_after"]["pages"] <= 2
    assert str(result["document"]).count("Company ") >= 9  # bullets were cut, but no job disappeared


def test_cover_letter(flow, cv_file):
    flow.start(cv=cv_file)
    flow.answer(action="finish")
    assert flow.call("POST", "/cover-letter").status_code == 409  # the CV comes first
    flow.call("POST", "/generate")
    letter = flow.call("POST", "/cover-letter")
    assert letter.status_code == 201 and len(letter.json()["cover_letter"]) >= 2
    assert flow.call("GET").json()["stage"] == "completed"
