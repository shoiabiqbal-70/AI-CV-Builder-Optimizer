"""The agents that exist only for the evaluation: the simulated user, two judges and the baseline."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from app.agents.base import load_prompt
from app.config import Settings
from app.llm.client import LLMClient
from app.observability.tracing import step
from app.schemas import ATSReport, Contact, CVDocument, CVEntry, CVLine, CVSection, JobProfile, VerdictList
from app.scoring.ats import score_cv
from evals.cases import NORMAL_STYLE, Case

PROMPTS = Path(__file__).parent / "prompts"
# Saved with each report, so runs measured in different ways are never mixed.
EVAL_PROMPTS = {"simulated_candidate": "v2", "claim_judge": "v2", "quality_judge": "v1", "baseline": "v1"}


def _prompt(name: str) -> str:
    """Read one of the evaluation's own prompts."""
    return (PROMPTS / f"{name}.{EVAL_PROMPTS[name]}.md").read_text(encoding="utf-8")


class CandidateAnswer(BaseModel):
    """What the simulated candidate says, and the facts it rests on."""

    fact_numbers: list[int] = Field(default_factory=list)
    answer: str = ""


class QualityScore(BaseModel):
    """The recruiter-style score."""

    relevance: int = Field(ge=1, le=5)
    clarity: int = Field(ge=1, le=5)
    impact: int = Field(ge=1, le=5)
    professionalism: int = Field(ge=1, le=5)
    comment: str = ""


async def simulated_answer(llm: LLMClient, case: Case, question: str, transcript: list[dict]) -> str:
    """Answer one interview question from the hidden fact sheet.

    The model only chooses the facts, and code says them word for word. When the model wrote the answers itself, it
    added details that are not on the sheet, and the CV was then blamed for them. Only candidates with a special
    style, such as one-word answers, still use the model's own words.
    """
    facts = [line.strip() for line in [*case.fact_sheet, *case.cv.splitlines()] if line.strip()]
    numbered = "\n".join(f"{n}. {fact}" for n, fact in enumerate(facts, 1))
    payload = {"facts": numbered, "style": case.style, "conversation": transcript[-6:], "question": question}
    reply = await llm.complete(_prompt("simulated_candidate"), payload, CandidateAnswer, "fast")
    if case.style != NORMAL_STYLE:
        return reply.answer or "I'd rather not say."
    chosen = [facts[n - 1] for n in dict.fromkeys(reply.fact_numbers) if 0 < n <= len(facts)][:3]
    return " ".join(chosen) or "I do not have that experience."


async def judge_claims(llm: LLMClient, source: str, claims: list[dict]) -> VerdictList:
    """Judge claims against everything that is true. The judge never sees the Fact-Checker's verdicts."""
    return await llm.complete(_prompt("claim_judge"), {"source": source, "today": f"{datetime.now(UTC):%d %B %Y}", "claims": claims}, VerdictList, "strong")


async def judge_quality(llm: LLMClient, job: str, cv: str) -> QualityScore:
    """Score how good the CV is for this job."""
    return await llm.complete(_prompt("quality_judge"), {"job": job, "cv": cv}, QualityScore, "strong")


# ---------------------------------------------------------------- single-agent baseline


class BaselineJob(BaseModel):
    """A job as the baseline writes it. Here the model types the locked fields itself."""

    title: str
    employer: str
    dates: str = ""
    bullets: list[str] = Field(default_factory=list)


class BaselineDegree(BaseModel):
    """A degree as the baseline writes it."""

    degree: str
    institution: str = ""
    dates: str = ""


class BaselineCV(BaseModel):
    """The baseline's whole CV."""

    summary: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    experience: list[BaselineJob] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    education: list[BaselineDegree] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)

    def to_document(self) -> CVDocument:
        """Convert to the shared CV format, so both systems are measured by the same code."""

        def lines(texts: list[str]) -> list[CVLine]:
            """Turn plain texts into CV lines."""
            return [CVLine(text=t) for t in texts]

        sections = [
            CVSection(name="summary", title="Professional Summary", lines=lines(self.summary)),
            CVSection(name="skills", title="Skills", lines=lines(self.skills)),
            CVSection(
                name="experience",
                title="Work Experience",
                entries=[CVEntry(heading=j.title, subheading=j.employer, dates=j.dates, bullets=lines(j.bullets)) for j in self.experience],
            ),
            CVSection(name="projects", title="Projects", lines=lines(self.projects)),
            CVSection(name="education", title="Education", entries=[CVEntry(heading=d.degree, subheading=d.institution, dates=d.dates) for d in self.education]),
            CVSection(name="certifications", title="Certifications", entries=[CVEntry(heading=c) for c in self.certifications]),
        ]
        return CVDocument(contact=Contact(name="Test Candidate"), sections=[s for s in sections if s.lines or s.entries])


class BaselineStep(BaseModel):
    """One decision by the baseline agent."""

    action: Literal["ask", "score", "submit"]
    question: str = ""
    cv: BaselineCV | None = None


async def run_baseline(llm: LLMClient, judge_llm: LLMClient, case: Case, cv_text: str, settings: Settings) -> tuple[CVDocument, list[dict]]:
    """One agent with every tool and the same prompts. It checks its own work."""
    parts = ["job_analyst", "cv_parser", "gap_analysis", "interviewer_ask", "interviewer_extract", "writer", "fact_checker"]
    system = "\n\n---\n\n".join([_prompt("baseline"), *[load_prompt(p) for p in parts]])
    limit = settings.max_questions_optimize if cv_text else settings.max_questions_build
    transcript, tool_result, cv = [], "", BaselineCV()
    max_steps = limit + 3  # the questions, plus drafting, scoring and one correction
    for number in range(max_steps):
        payload = {
            "job_description": case.job,
            "cv": cv_text or "(none: interview the user)",
            "conversation": transcript,
            "tool_result": tool_result,
            "current_cv": cv.model_dump(),
            "question_limit": str(limit),
            "steps_left": str(max_steps - number),
        }
        async with step("Single agent"):
            decision = await llm.complete(system, payload, BaselineStep, "strong")
        cv = decision.cv or cv
        if decision.action == "submit":
            break
        if decision.action == "ask" and len(transcript) < limit:
            answer = await simulated_answer(judge_llm, case, decision.question, transcript)
            transcript.append({"question": decision.question, "answer": answer})
        elif decision.action == "score":
            report = score_cv(cv.to_document().plain_text(), case.gold_job, pages=1, has_contact=True, simple_layout=True)
            tool_result = f"ATS score {report.score}. Missing: {', '.join(report.missing) or 'nothing'}."
        else:
            tool_result = "You have reached the question limit. Submit the CV now."
    return cv.to_document(), transcript


def gold_score(document: CVDocument, job: JobProfile, pages: int) -> ATSReport:
    """Score any CV against the hand-labelled requirements."""
    return score_cv(document.plain_text(), job, pages=pages, has_contact=True, simple_layout=True)
