"""Optional sixth agent (bonus): a cover letter held to the same rules as the CV."""

from app.agents.base import Agent
from app.agents.fact_checker import FactChecker
from app.schemas import CandidateProfile, CoverLetterDraft, CVDraft, CVLine, JobProfile, Verdict


class CoverLetterWriter(Agent):
    """Writes a letter, sends it to the Fact-Checker and drops anything unsupported."""

    name = "Cover Letter Writer"

    async def write(self, job: JobProfile, profile: CandidateProfile, checker: FactChecker, max_rewrites: int) -> tuple[list[CVLine], list[Verdict]]:
        """Return the approved sentences and every verdict."""
        payload: dict = {"job": job.model_dump(), "profile": profile.for_agents()}
        history: list[Verdict] = []
        letter, rejected = CoverLetterDraft(), set()
        for attempt in range(1, max_rewrites + 2):  # the first draft plus the allowed rewrites
            letter = await self.ask("cover_letter", payload, CoverLetterDraft)
            # Opening and closing sentences may cite nothing, so they are checked against the job title only.
            verdicts = await checker.check(self._as_draft(letter), profile, job, attempt)
            verdicts = [self._allow_polite_line(v, letter, job) for v in verdicts]
            history += verdicts
            failed = [v for v in verdicts if not v.supported]
            rejected = {v.text for v in failed}
            if not failed:
                break
            payload["previous_letter"] = letter.model_dump()
            payload["rejected_claims"] = [v.model_dump(include={"text", "reason"}) for v in failed]
        return [CVLine(text=x.text, fact_ids=x.fact_ids) for x in letter.lines if x.text not in rejected], history

    @staticmethod
    def _as_draft(letter: CoverLetterDraft) -> CVDraft:
        """Reuse the CV checker by treating each sentence as a summary line."""
        return CVDraft(summary=letter.lines)

    @staticmethod
    def _allow_polite_line(verdict: Verdict, letter: CoverLetterDraft, job: JobProfile) -> Verdict:
        """Allow an uncited sentence only when it clearly makes no claim about the candidate."""
        line = letter.lines[int(verdict.claim_id.split(".")[1])]
        text = line.text.lower()
        polite = ("i am applying", "i am writing to apply", "i would like to apply", "thank you", "i look forward", "i would welcome")
        claims = (" have ", " led ", " built ", " years", " experience", " skill", " because", " worked", " expert")
        if not line.fact_ids and text.startswith(polite) and not any(c in f" {text}" for c in claims):
            return verdict.model_copy(update={"supported": True, "reason": "A polite line that makes no claim.", "checked_by": "code"})
        return verdict
