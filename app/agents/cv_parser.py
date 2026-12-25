"""Agent 2 (Path B): copies the facts out of an uploaded CV."""

from app.agents.base import Agent
from app.agents.evidence import Added, add_findings
from app.schemas import CandidateProfile, Findings


class CVParser(Agent):
    """Turns CV text into facts, each with its CV section and the exact words that prove it."""

    name = "CV Parser"

    async def parse(self, cv_text: str) -> tuple[CandidateProfile, Added]:
        """Read a CV whose contact details have already been masked."""
        found = await self.ask("cv_parser", {"cv": cv_text}, Findings)
        profile = CandidateProfile()
        result = add_findings(profile, found, source_type="cv", location="CV", text=cv_text)
        return profile, result
