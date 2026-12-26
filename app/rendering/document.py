"""Turns a checked draft into the finished CV. Locked fields are copied here, by code."""

from app.guardrails import output_problem
from app.schemas import DEFAULT_ORDER, CandidateProfile, CVDocument, CVDraft, CVEntry, CVLine, CVSection, DraftLine

TITLES = {
    "summary": "Professional Summary",
    "skills": "Skills",
    "experience": "Work Experience",
    "projects": "Projects",
    "education": "Education",
    "certifications": "Certifications",
    "languages": "Languages",
}


def _dates(start: str, end: str) -> str:
    """Join two dates in one consistent style."""
    return " – ".join(d for d in (start, end) if d)


def build_document(draft: CVDraft, profile: CandidateProfile, rejected: set[str]) -> CVDocument:
    """Combine approved lines with employers, titles, dates and degrees from the profile."""

    def approved(lines: list[DraftLine]) -> list[CVLine]:
        """Drop rejected, empty and repeated lines."""
        kept: dict[str, CVLine] = {}  # keyed by text, which also removes repeated lines
        for line in lines:
            if line.text.strip() and line.text not in rejected:
                kept.setdefault(line.text.lower(), CVLine(text=line.text.strip(), fact_ids=line.fact_ids))
        return list(kept.values())

    # Only the first entry for a job is used, and unknown ids are never looked up.
    bullets: dict[str, list[DraftLine]] = {}
    for entry in draft.experiences:
        bullets.setdefault(entry.experience_id, entry.bullets)

    def own_words(job_id: str) -> list[CVLine]:
        """Two lines from the user's own CV, for a job the Writer left empty. Nothing is reworded, so nothing can be invented."""
        facts = [f for f in profile.facts if f.experience_id == job_id and f.kind != "skill" and f.source.type == "cv"]
        lines = [(f.source.quote.strip(" -•*▪●◦‣·–"), f.id) for f in facts]
        return [CVLine(text=text, fact_ids=[i]) for text, i in lines if len(text.split()) > 2 and not output_problem(text)][:2]

    # Every job in the profile is printed, even if the Writer forgot it, so no job silently disappears.
    jobs = [
        CVEntry(heading=e.title, subheading=e.employer, dates=_dates(e.start, e.end), fact_ids=[e.id], bullets=approved(bullets.get(e.id, [])) or own_words(e.id))
        for e in profile.experiences
    ]
    degrees = [CVEntry(heading=d.degree, subheading=d.institution, dates=_dates(d.start, d.end), fact_ids=[d.id]) for d in profile.education]
    certificates = [CVEntry(heading=c.name, subheading=c.issuer, dates=c.date, fact_ids=[c.id]) for c in profile.certifications]
    content = {
        "summary": {"lines": approved(draft.summary)},
        "skills": {"lines": approved(draft.skills)},
        "experience": {"entries": jobs},
        "projects": {"lines": approved(draft.projects)},
        "education": {"entries": degrees},
        "certifications": {"entries": certificates},
        "languages": {"lines": [CVLine(text=f"{x.name.strip()} ({x.level})") for x in profile.languages]},
    }
    order = list(dict.fromkeys([*draft.section_order, *DEFAULT_ORDER]))  # adds any section the Writer left out
    sections = [CVSection(name=name, title=TITLES[name], **content[name]) for name in order if any(content[name].values())]
    return CVDocument(contact=profile.contact, sections=sections)


def shorten_once(document: CVDocument) -> bool:
    """Remove one low-priority bullet. Returns False when there is nothing left to remove."""
    entries = [e for s in document.sections if s.name == "experience" for e in s.entries if e.bullets]
    if not entries:
        return False
    longest = max(len(e.bullets) for e in entries)
    # Among the jobs with the most bullets, cut from the oldest one, which is listed last.
    [e for e in entries if len(e.bullets) == longest][-1].bullets.pop()
    return True
