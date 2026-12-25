"""The ATS score and the honest match level. Pure code: the same CV always gets the same score."""

import re

from app.schemas import ATSReport, JobProfile, MatchReport, Skill
from app.text_match import has_term

# The points for each part add up to 100. DESIGN.md explains why.
WEIGHTS = {"must_have": 45, "nice_to_have": 15, "keywords": 10, "sections": 15, "length": 10, "formatting": 5}

_SECTION_PATTERNS = {
    "summary": r"summary|profile|objective|about me",
    "experience": r"experience|employment|work history|projects",  # projects count for new graduates
    "skills": r"skills|technologies|competencies",
    "education": r"education|qualifications|academic",
}


def _coverage(text: str, skills: list[Skill]) -> tuple[float, list[str], list[str]]:
    """Return the share of skills found, with the found and missing names."""
    found = [s.name for s in skills if has_term(text, s.name, s.synonyms)]
    missing = [s.name for s in skills if s.name not in found]
    return (len(found) / len(skills) if skills else 0.0), found, missing


def _has_heading(text: str, pattern: str) -> bool:
    """True if a short line looks like this section's heading."""
    return any(len(line.split()) <= 5 and re.search(rf"\b({pattern})\b", line, re.IGNORECASE) for line in text.splitlines())


def score_cv(text: str, job: JobProfile, *, pages: int, has_contact: bool, simple_layout: bool) -> ATSReport:
    """Score a CV. The same function scores the CV before and after, so the two are comparable."""
    must, must_found, must_missing = _coverage(text, job.must_have)
    nice, nice_found, nice_missing = _coverage(text, job.nice_to_have)
    words, word_found, word_missing = _coverage(text, [Skill(name=k) for k in job.keywords])
    sections = sum(_has_heading(text, p) for p in _SECTION_PATTERNS.values()) + has_contact
    word_count = len(text.split())
    # One or two pages with real content is ideal. Three pages gets half, longer gets nothing.
    length = 0.5 if word_count < 120 else {1: 1.0, 2: 1.0, 3: 0.5}.get(pages, 0.0)
    parts = {
        "must_have": must * WEIGHTS["must_have"],
        "nice_to_have": nice * WEIGHTS["nice_to_have"],
        "keywords": words * WEIGHTS["keywords"],
        "sections": sections / (len(_SECTION_PATTERNS) + 1) * WEIGHTS["sections"],
        "length": length * WEIGHTS["length"],
        "formatting": (1.0 if simple_layout else 0.0) * WEIGHTS["formatting"],
    }
    # If the job post names no nice-to-haves, say, that part is left out and the rest is scaled to 100.
    unused = {"must_have": not job.must_have, "nice_to_have": not job.nice_to_have, "keywords": not job.keywords}
    possible = sum(points for name, points in WEIGHTS.items() if not unused.get(name))
    return ATSReport(
        score=round(100 * sum(parts.values()) / possible),
        parts={name: round(value, 1) for name, value in parts.items()},
        matched=must_found + nice_found + word_found,
        missing=must_missing + nice_missing + word_missing,
        must_have_coverage=round(must, 3),
        pages=pages,
    )


def judge_match(job: JobProfile, report: ATSReport) -> MatchReport:
    """Say plainly how well the candidate fits, using only the must-haves."""
    if not job.must_have:
        return MatchReport(level="unknown", message="This job post lists no clear requirements, so we cannot judge the match.")
    missing = [s.name for s in job.must_have if s.name in report.missing]
    share = f"{len(job.must_have) - len(missing)} of {len(job.must_have)} must-have requirements"
    if report.must_have_coverage >= 0.75:
        level, message = "strong", f"Strong match: your CV shows {share}."
    elif report.must_have_coverage >= 0.5:
        level, message = "partial", f"Partial match: your CV shows {share}."
    else:
        level = "weak"
        message = f"Weak match: your CV shows only {share}. We have not hidden the gaps. A role that needs fewer of the missing skills may suit you better."
    return MatchReport(level=level, message=message, missing_must_haves=missing)
