"""Turns a checked draft into the finished CV. Locked fields are copied here, by code."""

import re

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


_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
_NAMED = re.compile(r"([a-z]+)\.?,?\s+((?:19|20)\d{2})", re.IGNORECASE)
_NUMBERED = re.compile(r"(0?[1-9]|1[0-2])\s*[/.-]\s*((?:19|20)\d{2})")


def _month_and_year(date: str) -> tuple[str, str]:
    """How a date is written and its short form, or two empty strings if it is not a month with a year."""
    if numbered := _NUMBERED.fullmatch(date.strip()):
        return "number", f"{_MONTHS[int(numbered[1]) - 1][:3]} {numbered[2]}"
    if named := _NAMED.fullmatch(date.strip()):
        word = named[1].capitalize()
        if word in _MONTHS:  # "May" is the same in both styles, so it never counts as a mixture
            return "" if word == "May" else "long", f"{word[:3]} {named[2]}"
        if word == "Sept" or word in [m[:3] for m in _MONTHS]:
            return "short", f"{word[:3]} {named[2]}"
    return "", ""


def one_date_style(dates: list[str]) -> dict[str, str]:
    """How to print each date. Dates stay as the user wrote them, unless they mix styles such as "March 2021" and "01/2019".

    Then all of them become "Mar 2021". Only the look changes: a month is never added or guessed.
    """
    forms = {d: _month_and_year(d) for d in dates}
    mixed = len({style for style, _ in forms.values() if style}) > 1
    return {d: short if mixed and short else d for d, (_, short) in forms.items()}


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

    dated = [*profile.experiences, *profile.education]
    printed = one_date_style([d for item in dated for d in (item.start, item.end)] + [c.date for c in profile.certifications])

    def _dates(start: str, end: str) -> str:
        """Join two dates in one consistent style."""
        return " – ".join(printed[d] for d in (start, end) if d)

    # Every job in the profile is printed, even if the Writer forgot it, so no job silently disappears.
    jobs = [
        CVEntry(heading=e.title, subheading=e.employer, dates=_dates(e.start, e.end), fact_ids=[e.id], bullets=approved(bullets.get(e.id, [])) or own_words(e.id))
        for e in profile.experiences
    ]
    degrees = [CVEntry(heading=d.degree, subheading=d.institution, dates=_dates(d.start, d.end), fact_ids=[d.id]) for d in profile.education]
    certificates = [CVEntry(heading=c.name, subheading=c.issuer, dates=printed[c.date], fact_ids=[c.id]) for c in profile.certifications]
    in_jobs = {b.text.lower().rstrip(".") for job in jobs for b in job.bullets}
    content = {
        "summary": {"lines": approved(draft.summary)},
        "skills": {"lines": approved(draft.skills)},
        "experience": {"entries": jobs},
        "projects": {"lines": [p for p in approved(draft.projects) if p.text.lower().rstrip(".") not in in_jobs]},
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
