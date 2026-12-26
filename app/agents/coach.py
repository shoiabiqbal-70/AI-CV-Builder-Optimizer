"""Two optional helpers for after the CV: interview practice and texts for LinkedIn and recruiters.

Both follow the CV's rule: a sentence about the user must cite facts and pass the Fact-Checker.
"""

from app.agents.base import Agent
from app.agents.cover_letter import CoverLetterWriter
from app.agents.fact_checker import FactChecker
from app.guardrails import output_problem
from app.schemas import (
    CandidateProfile,
    CoverLetterDraft,
    CVDraft,
    CVLine,
    DraftLine,
    InterviewPrepDraft,
    JobProfile,
    Outreach,
    OutreachDraft,
    PrepQuestion,
    Verdict,
)


class InterviewCoach(Agent):
    """Predicts interview questions and suggests answers from the user's own facts."""

    name = "Interview Coach"

    async def prepare(self, job: JobProfile, profile: CandidateProfile, missing: list[str], checker: FactChecker) -> tuple[list[PrepQuestion], list[Verdict]]:
        """Return the questions, without any talking point that the Fact-Checker rejected."""
        draft = await self.ask("interview_coach", {"job": job.model_dump(), "missing": missing, "profile": profile.for_agents()}, InterviewPrepDraft)
        questions = [q for q in draft.questions if q.question.strip() and not output_problem(q.question)][:10]
        points = [p for q in questions if q.kind != "gap" for p in q.points]
        verdicts = await checker.check(CVDraft(summary=points), profile, job, 1)
        rejected = {v.text for v in verdicts if not v.supported}
        prepared = []
        for q in questions:
            kept = [] if q.kind == "gap" else [CVLine(text=p.text, fact_ids=p.fact_ids) for p in q.points if p.text not in rejected]
            prepared.append(PrepQuestion(question=q.question, kind=q.kind, why=q.why, tip=q.tip, points=kept))
        return prepared, verdicts


class OutreachWriter(Agent):
    """Writes a LinkedIn headline, an About text and a message to a recruiter."""

    name = "Outreach Writer"

    async def write(self, job: JobProfile, profile: CandidateProfile, checker: FactChecker) -> tuple[Outreach, list[Verdict]]:
        """Return the three texts, without any sentence that the Fact-Checker rejected."""
        draft = await self.ask("outreach", {"job": job.model_dump(), "profile": profile.for_agents()}, OutreachDraft)
        lines: list[DraftLine] = [draft.headline, *draft.about, *draft.message]
        verdicts = await checker.check(CVDraft(summary=lines), profile, job, 1)
        polite = CoverLetterDraft(lines=lines)
        verdicts = [CoverLetterWriter.allow_polite_line(v, polite, job) for v in verdicts]
        rejected = {v.text for v in verdicts if not v.supported}

        def kept(items: list[DraftLine]) -> str:
            """Join the sentences that were not rejected."""
            return " ".join(x.text.strip() for x in items if x.text.strip() and x.text not in rejected)

        return Outreach(headline=kept([draft.headline]), about=kept(draft.about), message=kept(draft.message)), verdicts
