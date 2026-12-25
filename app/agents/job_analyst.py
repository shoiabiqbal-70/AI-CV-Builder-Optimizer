"""Agent 1: reads the job description."""

from app.agents.base import Agent
from app.errors import BadInput
from app.guardrails import remove_injection_lines
from app.schemas import JobProfile, Skill
from app.text_match import has_term


def _unique(skills: list[Skill], seen: set[str]) -> list[Skill]:
    """Drop repeated skills. `seen` is shared so must-haves win over nice-to-haves."""
    kept = []
    for skill in skills:
        key = skill.name.strip().lower()
        if key and key not in seen:
            seen.add(key)
            kept.append(skill)
    return kept


class JobAnalyst(Agent):
    """Turns a job description into a JobProfile."""

    name = "Job Analyst"

    async def analyze(self, job_text: str) -> JobProfile:
        """Extract what the employer asks for, or raise BadInput if the text is not a job post."""
        clean, _ = remove_injection_lines(job_text)
        job = await self.ask("job_analyst", {"job_description": clean}, JobProfile)
        if not job.is_job_description:
            raise BadInput("This does not look like a job description. Paste the full job post.", code="not_a_job")
        seen: set[str] = set()
        job.must_have = _unique(job.must_have, seen)[:12]  # a very long post still gives a usable list
        job.nice_to_have = _unique(job.nice_to_have, seen)[:10]
        # Keep only keywords that are really in the post, so the ATS score cannot reward made-up ones.
        job.keywords = [k for k in dict.fromkeys(job.keywords) if has_term(clean, k) and k.lower() not in seen][:10]
        job.responsibilities = job.responsibilities[:8]
        return job
