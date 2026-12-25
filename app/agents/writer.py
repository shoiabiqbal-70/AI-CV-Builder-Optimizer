"""Agent 4: writes the tailored CV from confirmed facts."""

from app.agents.base import Agent
from app.schemas import CandidateProfile, CVDraft, JobProfile, Verdict


class Writer(Agent):
    """Drafts the CV. Every line cites facts, and jobs are named only by id."""

    name = "Writer"

    async def write(self, job: JobProfile, profile: CandidateProfile, previous: CVDraft | None = None, rejected: list[Verdict] | None = None) -> CVDraft:
        """Write a first draft, or fix the lines the Fact-Checker rejected."""
        payload: dict = {"job": job.model_dump(), "profile": profile.for_agents()}
        if previous and rejected:
            payload["previous_draft"] = previous.model_dump()
            payload["rejected_claims"] = [v.model_dump(include={"claim_id", "text", "reason"}) for v in rejected]
        return await self.ask("writer", payload, CVDraft)
