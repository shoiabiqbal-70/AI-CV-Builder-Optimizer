"""Agent 4: writes the tailored CV from confirmed facts."""

from app.agents.base import Agent
from app.schemas import CandidateProfile, CVDraft, DraftLine, JobProfile, Verdict
from app.text_match import has_term, shows_skill


def add_proven_skills(draft: CVDraft, job: JobProfile, profile: CandidateProfile) -> CVDraft:
    """Add skills that the job asks for and the user's own facts show, if the model left them out.

    Only the plain name counts here, not the synonyms a model suggested. The Fact-Checker still checks each one.
    """
    wanted = [s.name for s in [*job.must_have, *job.nice_to_have]]
    missing = []
    for name in wanted:
        proof = [f.id for f in profile.facts if shows_skill(f.text, name, used=True) and not _denied(f.source.quote, name)]
        if proof and not any(has_term(line.text, name) for line in draft.skills):
            missing.append(DraftLine(text=name, fact_ids=proof, reason="The job asks for this and your facts show it."))
    # Put them after the skills the job wants, and before the others.
    place = next((i for i, line in enumerate(draft.skills) if not any(has_term(line.text, name) for name in wanted)), len(draft.skills))
    draft.skills[place:place] = missing
    return draft


def _denied(quote: str, name: str) -> bool:
    """True if the user's own words mention the skill only to say they do not have it."""
    return has_term(quote, name) and not shows_skill(quote, name, used=True)


class Writer(Agent):
    """Drafts the CV. Every line cites facts, and jobs are named only by id."""

    name = "Writer"

    async def write(self, job: JobProfile, profile: CandidateProfile, previous: CVDraft | None = None, rejected: list[Verdict] | None = None) -> CVDraft:
        """Write a first draft, or fix the lines the Fact-Checker rejected."""
        payload: dict = {"job": job.model_dump(), "profile": profile.for_agents()}
        if previous and rejected:
            payload["previous_draft"] = previous.model_dump()
            payload["rejected_claims"] = [v.model_dump(include={"claim_id", "text", "reason"}) for v in rejected]
        return add_proven_skills(await self.ask("writer", payload, CVDraft), job, profile)
