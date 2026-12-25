"""The most important tests: false claims must not reach the CV."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from app.agents.evidence import add_findings
from app.agents.fact_checker import FactChecker
from app.llm.fake import FakeLLM
from app.main import create_app
from app.schemas import CandidateProfile, CVDraft, DraftExperience, DraftLine, Experience, Fact, Findings, JobProfile, Skill, Source, VerdictList
from tests.conftest import Flow

SOURCE = Source(type="cv", location="Experience", quote="")


@pytest.fixture
def profile() -> CandidateProfile:
    return CandidateProfile(
        experiences=[
            Experience(id="E1", employer="Northwind Labs", title="Developer", start="2021", end="2023", source=SOURCE),
            Experience(id="E2", employer="Bluebird Studio", title="Intern", start="2020", end="2021", source=SOURCE),
        ],
        facts=[
            Fact(id="F1", kind="achievement", text="Helped build a Python service for 20,000 orders a day", experience_id="E1", source=SOURCE),
            Fact(id="F2", kind="responsibility", text="Wrote reports for a team of four", experience_id="E2", source=SOURCE),
            Fact(id="F3", kind="skill", text="Python", source=SOURCE),
        ],
    )


JOB = JobProfile(title="Backend Developer", must_have=[Skill(name="Python"), Skill(name="Zephyr Tool")])


def check(profile, text, ids, job_id="E1", llm=None):
    """Check one bullet and return its verdict."""
    draft = CVDraft(experiences=[DraftExperience(experience_id=job_id, bullets=[DraftLine(text=text, fact_ids=ids)])])
    return asyncio.run(FactChecker(llm or FakeLLM()).check(draft, profile, JOB, attempt=1))[0]


@pytest.mark.parametrize(
    ("text", "ids", "reason"),
    [
        ("Built a Python service for 50,000 orders a day", ["F1"], "50000"),  # changed number
        ("Built a Python service, raising sales by 30%", ["F1"], "30"),  # invented number
        ("Built a Python and Kubernetes service", ["F1"], "Kubernetes"),  # invented common skill
        ("Built a Python service with Zephyr Tool", ["F1"], "Zephyr Tool"),  # invented skill copied from the job
        ("Built a Python service", [], "does not cite"),
        ("Built a Python service", ["F99"], "do not exist"),
        ("Wrote reports for a team of 4", ["F2"], "different job"),  # belongs to E2, not E1
        ("Married developer who built a Python service", ["F1"], "protected"),
        ("Young and energetic developer of a Python service", ["F1"], "discriminatory"),
    ],
)
def test_code_rejects_false_claims(profile, text, ids, reason):
    verdict = check(profile, text, ids)
    assert not verdict.supported and verdict.checked_by == "code"
    assert reason in verdict.reason


def test_honest_rewording_passes(profile):
    assert check(profile, "Helped build a Python service handling 20,000 daily orders", ["F1"]).supported
    assert check(profile, "Wrote reports for a team of 4", ["F2"], job_id="E2").supported  # "four" equals 4


def test_missing_verdict_counts_as_rejected(profile):
    class SilentLLM(FakeLLM):
        async def complete(self, system, payload, output, tier):
            return VerdictList()  # the model forgot to answer

    assert not check(profile, "Helped build a Python service", ["F1"], llm=SilentLLM()).supported


def test_checker_never_sees_the_job(profile):
    seen = {}

    class SpyLLM(FakeLLM):
        async def complete(self, system, payload, output, tier):
            seen.update(payload=payload, tier=tier)
            return await super().complete(system, payload, output, tier)

    check(profile, "Helped build a Python service", ["F1"], llm=SpyLLM())
    assert list(seen["payload"]) == ["claims"] and "Backend Developer" not in str(seen["payload"])
    assert seen["tier"] == "strong"  # a different model from the Writer's


def run_to_result(settings, llm, cv_file):
    """Generate a CV and return the result and the activity list."""
    with TestClient(create_app(settings, llm)) as client:
        flow = Flow(client)
        flow.start(cv=cv_file)
        flow.answer(action="finish")
        return flow.call("POST", "/generate").json(), flow.call("GET", "/activity").json()


def test_planted_fabrication_is_rejected_and_rewritten(settings, cv_file):
    result, events = run_to_result(settings, FakeLLM(plant_fabrication=True), cv_file)
    assert "Kubernetes" not in str(result["document"]) and "45%" not in str(result["document"])
    rejected = [v for e in events for v in e["verdicts"] if not v["supported"]]
    assert rejected and "45" in rejected[0]["reason"]  # the user can see what was refused, and why
    assert [e["agent"] for e in events][-5:] == ["Writer", "Fact-Checker", "Writer", "Fact-Checker", "System"]


def test_rewrite_loop_stops_and_the_claim_is_deleted(settings, cv_file):
    class StubbornLLM(FakeLLM):
        def _CVDraft(self, payload):
            self.plant_fabrication = True
            return super()._CVDraft({k: v for k, v in payload.items() if k != "rejected_claims"})  # lies every time

    result, events = run_to_result(settings, StubbornLLM(), cv_file)
    assert sum(e["agent"] == "Writer" for e in events) == 3  # the first draft and two rewrites
    assert "Kubernetes" not in str(result["document"])
    assert any(e["action"] == "Deleted unsupported claims" for e in events)


def test_agent_findings_need_proof():
    """A model that misreads a CV cannot create facts."""
    cv = "Developer | Acme Foods | 2020 - 2022\n- Used Python for reports"
    found = Findings.model_validate(
        {
            "experiences": [
                {"title": "Developer", "employer": "Acme Foods", "start": "2020", "end": "2023", "quote": "Developer | Acme Foods"},
                {"title": "Director", "employer": "Acme Foods", "quote": "Developer"},
            ],
            "facts": [
                {"kind": "skill", "text": "Python", "quote": "Used Python"},
                {"kind": "skill", "text": "Rust", "quote": "Used Python"},
                {"kind": "achievement", "text": "Saved 90 hours", "quote": "Used Python for reports"},
                {"kind": "other", "text": "Reports", "quote": "words that are not there"},
            ],
        }
    )
    profile = CandidateProfile()
    result = add_findings(profile, found, source_type="cv", location="CV", text=cv)
    assert [e.title for e in profile.experiences] == ["Developer"]
    assert profile.experiences[0].end == ""  # 2023 is not in the CV, so the date is left blank and asked about
    assert [f.text for f in profile.facts] == ["Python"]
    assert len(result.dropped) == 4
