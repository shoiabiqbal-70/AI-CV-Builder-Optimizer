"""The problems that the first full evaluation found. Each test repeats what went wrong."""

import asyncio
import io

from docx import Document

from app.agents.cv_parser import CVParser
from app.agents.evidence import add_findings
from app.agents.fact_checker import FactChecker
from app.agents.interview_policy import after_answer, choose_next, close_named_gaps, plan_build
from app.agents.interviewer import Interviewer
from app.agents.writer import Writer, add_proven_skills
from app.config import Settings
from app.guardrails import output_problem
from app.llm.fake import FakeLLM
from app.parsing.files import extract_text
from app.rendering.document import build_document
from app.schemas import CandidateProfile, CVDraft, DraftLine, Experience, Fact, Findings, FoundFact, JobProfile, Skill, Source
from app.scoring.changelog import build_change_log
from app.text_match import shows_skill

TWO_JOBS = """Experience
Junior DevOps Engineer | Millstone Digital | Jun 2025 - Present
- Helped maintain Jenkins pipelines for 3 web applications
- Wrote Python scripts to clean up old
log files on Linux servers
Intern | Millstone Digital | Jan 2025 - May 2025
- Updated internal documentation
Skills
- Python
Hobbies
- Playing chess on Sundays"""


class Forgetful(FakeLLM):
    """Returns the jobs and the skills but no bullets, as the real model did with a six-page CV."""

    def _Findings(self, payload: dict) -> dict:
        found = super()._Findings(payload)
        return {**found, "facts": [f for f in found["facts"] if f["kind"] == "skill"]}


def parse(llm, text: str = TWO_JOBS):
    """Run the CV Parser and return the profile."""
    return asyncio.run(CVParser(llm).parse(text))[0]


def duties(profile: CandidateProfile) -> dict[str, list[str]]:
    """The non-skill facts of each job, by job title."""
    return {e.title: [f.text for f in profile.facts if f.experience_id == e.id and f.kind != "skill"] for e in profile.experiences}


def test_bullets_the_model_skips_are_still_stored():
    found = duties(parse(Forgetful()))
    assert found["Junior DevOps Engineer"] == [
        "Helped maintain Jenkins pipelines for 3 web applications",
        "Wrote Python scripts to clean up old log files on Linux servers",  # it had wrapped onto a second line
    ]
    assert found["Intern"] == ["Updated internal documentation"]
    assert "chess" not in str(found) and "Python" not in str(found["Intern"])


def test_nothing_is_stored_twice_when_the_model_does_its_job():
    profile = parse(FakeLLM(), TWO_JOBS.replace("old\nlog", "old log"))
    assert sum(len(d) for d in duties(profile).values()) == 3


def test_two_jobs_at_one_employer_keep_their_own_tasks():
    assert duties(parse(FakeLLM()))["Intern"] == ["Updated internal documentation"]


def test_word_bullets_are_marked():
    file, buffer = Document(), io.BytesIO()
    file.add_paragraph("Developer | Acme Foods | 2020 - 2022")
    file.add_paragraph("I am a developer who enjoys small teams, clear requirements and careful testing. " * 3)
    for line in ("Built the ordering service in Python", "Tested every release with the support team"):
        file.add_paragraph(line, style="List Bullet")
    file.save(buffer)
    assert "- Built the ordering service in Python" in extract_text(buffer.getvalue(), Settings()).text


def test_a_job_the_writer_leaves_empty_keeps_the_users_own_words():
    profile = parse(FakeLLM())
    draft = CVDraft()  # the Writer returned nothing at all
    document = build_document(draft, profile, set())
    jobs = next(s.entries for s in document.sections if s.name == "experience")
    assert [len(j.bullets) for j in jobs] == [2, 1]
    assert all(b.fact_ids and not output_problem(b.text) for j in jobs for b in j.bullets)
    kept = [c.after for c in build_change_log(profile, draft, document) if c.type == "kept"]
    assert "Updated internal documentation" in kept


JOB = JobProfile(title="Digital Marketing Manager", must_have=[Skill(name=n) for n in ("AWS", "Kubernetes", "Terraform", "CI/CD", "Linux", "Python")])


def test_past_jobs_are_asked_about_without_the_target_job():
    interview = plan_build(JOB, Settings())
    for topic in interview.topics[:2]:
        question = asyncio.run(Interviewer(FakeLLM()).word_question(topic, "new", JOB, CandidateProfile(), ""))
        assert "Digital Marketing Manager" not in question and "employer" in question


def ask(answers) -> tuple[list[str], CandidateProfile]:
    """Play an interview for someone with a job. answers(topic) returns (quality, answer)."""
    settings, interview = Settings(), plan_build(JOB, Settings())
    profile = CandidateProfile(experiences=[Experience(id="E1", employer="Granite", title="Supervisor", start="2019", end="Present", source=Source(type="interview", location="Answer 1"))])
    asked = []
    while following := choose_next(interview):
        topic, mode = following
        interview.current_id, interview.current_mode = topic.id, mode
        interview.asked += 1
        asked.append(topic.id)
        quality, text = answers(topic)
        if quality == "no_experience":
            close_named_gaps(interview, profile, text)
        after_answer(interview, profile, quality, 1 if quality == "clear" else 0, [], settings)
    return asked, profile


def test_one_answer_can_rule_out_several_skills():
    asked, profile = ask(lambda t: ("no_experience", "I have never used AWS, Kubernetes, Terraform, CI/CD or Linux.") if t.kind == "requirement" else ("clear", "Yes"))
    assert "must:Kubernetes" not in asked and "must:Linux" not in asked
    assert set(profile.confirmed_gaps) >= {"AWS", "Kubernetes", "Terraform", "CI/CD", "Linux"}
    assert "duties" in asked and len(asked) < 10  # it asks about the real work instead


def test_after_three_gaps_the_other_skills_share_one_question():
    asked, profile = ask(lambda t: ("no_experience", "No.") if t.kind in ("requirement", "nice_to_have") else ("clear", "Yes"))
    assert "must:grouped" in asked and "must:CI/CD" not in asked
    assert set(profile.confirmed_gaps) == {"AWS", "Kubernetes", "Terraform", "CI/CD", "Linux", "Python"}


def test_an_answer_with_but_rules_out_nothing_else():
    asked, _ = ask(lambda t: ("no_experience", "I have not used AWS, but I know Linux.") if t.id == "must:AWS" else ("clear", "Yes"))
    assert "must:Linux" in asked


def test_a_strong_match_is_still_asked_skill_by_skill():
    asked, _ = ask(lambda t: ("clear", "Yes"))
    assert "must:grouped" not in asked and "duties" not in asked and "must:Linux" in asked


def told(text: str, quote: str = "", kind: str = "responsibility") -> CandidateProfile:
    """A profile with one interview fact."""
    return CandidateProfile(facts=[Fact(id="F1", kind=kind, text=text, source=Source(type="interview", location="Answer 1", quote=quote or text))])


BACKEND = JobProfile(title="Backend Developer", must_have=[Skill(name="Docker"), Skill(name="Kubernetes")])


def skills(profile: CandidateProfile, *written: str) -> list[str]:
    """The skills of a draft after the check for missing ones."""
    return [s.text for s in add_proven_skills(CVDraft(skills=[DraftLine(text=w, fact_ids=["F1"]) for w in written]), BACKEND, profile).skills]


def test_a_proven_skill_the_writer_forgot_is_added_and_passes_the_fact_check():
    class ForgetsSkills(FakeLLM):
        def _CVDraft(self, payload: dict) -> dict:
            return {**super()._CVDraft(payload), "skills": []}

    profile = told("Used Docker to package the orders service")
    draft = asyncio.run(Writer(ForgetsSkills()).write(BACKEND, profile))
    assert [(s.text, s.fact_ids) for s in draft.skills] == [("Docker", ["F1"])]
    assert FactChecker(FakeLLM()).check_with_code("skill.0", draft.skills[0], "", profile, BACKEND) == ""


def test_skills_are_not_added_twice_or_without_real_use():
    assert skills(told("Used Docker at work"), "Docker", "Git") == ["Docker", "Git"]
    assert skills(told("Used Docker at work"), "Git") == ["Docker", "Git"]
    assert skills(told("Has never used Kubernetes")) == []
    assert skills(told("Followed a Kubernetes tutorial at home")) == []
    assert skills(told("Used Docker", "I used Docker. However, I have never used Kubernetes.")) == ["Docker"]
    assert skills(told("Knows Kubernetes", "I have never used Kubernetes.")) == []  # the model misread the answer


def test_fact_checker_rejects_a_skill_the_user_denied():
    profile = told("Used Docker for the parcel service", "I used Docker. However, I have never used Kubernetes.")
    check = lambda name: FactChecker(FakeLLM()).check_with_code("skill.0", DraftLine(text=name, fact_ids=["F1"]), "", profile, BACKEND)
    assert check("Docker") == "" and check("Kubernetes") == "This skill is not in the facts."
    assert shows_skill("Not only Docker, also Podman", "Docker") and not shows_skill("I haven't used Docker", "Docker")


def _proof_after(answer, *quotes):
    """Store facts from one interview answer, and return the proof that the first one keeps."""
    profile = CandidateProfile(experiences=[Experience(id=f"E{n}", employer=e, title="Developer", source=Source(type="interview", location="Answer 1")) for n, e in enumerate(("Northwind Labs", "Bluebird Studio"), 1)])
    add_findings(profile, Findings(facts=[FoundFact(text=q, quote=q) for q in quotes]), source_type="interview", location="Answer 2", text=answer)
    return profile.evidence()[profile.facts[-1].id]


def test_a_split_sentence_still_proves_both_halves():
    # The live service once deleted the best achievement, because "handles 20,000 orders" no longer said who built it.
    answer = "I like Python. I built a Python service with FastAPI that handles 20,000 orders a day. It runs on Linux."
    proof = _proof_after(answer, "built a Python service with FastAPI", "handles 20,000 orders a day")
    assert "I built a Python service with FastAPI that handles 20,000 orders a day." in proof
    assert "Linux" not in proof


def test_a_whole_sentence_is_not_used_when_it_could_prove_too_much():
    assert "Docker" not in _proof_after("I used Python every day but not Docker.", "used Python every day")
    assert "Bluebird" not in _proof_after("At Northwind Labs I fixed bugs and at Bluebird Studio I led a team.", "I fixed bugs")
