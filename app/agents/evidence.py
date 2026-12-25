"""Checks what an agent says it found against the user's real words, then stores it as facts.

Both the CV Parser and the Interviewer pass their findings through here. A model can misread a CV,
so nothing becomes a fact until code has found it in the source text.
"""

import re
from dataclasses import dataclass, field

from app.guardrails import output_problem
from app.schemas import CandidateProfile, Certification, Education, Experience, Fact, Findings, Source
from app.text_match import contains_quote, contains_words, has_term, missing_numbers, normalize

_PRESENT = {"present", "current", "currently", "now", "today", "ongoing", "still", "date"}


@dataclass
class Added:
    """The result of storing findings."""

    added: int = 0
    dropped: list[str] = field(default_factory=list)  # what could not be proven
    conflicts: list[dict] = field(default_factory=list)  # two different dates for the same job


def _verbatim(evidence: str, value: str) -> bool:
    """True if a locked field is written in the source as whole words and in the same order."""
    return bool(value.strip()) and contains_words(evidence, value) and contains_quote(evidence, value)


def clean_date(value: str, evidence: str) -> str:
    """Keep a date only if the user wrote it. "now" and "current" become "Present"."""
    value = value.strip()
    if normalize(value) in _PRESENT:
        spoken = set(re.findall(r"[a-z]+", normalize(evidence)))
        return "Present" if spoken & _PRESENT else ""
    return value if _verbatim(evidence, value) else ""


def _years(value: str) -> set[str]:
    """The years in a date. "Mar 2019" and "2019" agree; "2019" and "2020" do not."""
    return set(re.findall(r"(?:19|20)\d{2}", value))


def _dates_conflict(old: str, new: str) -> bool:
    """True if two dates for the same thing cannot both be right."""
    if not old or not new:
        return False
    if "Present" in (old, new):
        return old != new
    return bool(_years(old) and _years(new) and _years(old) != _years(new))


def _find_job(profile: CandidateProfile, employer: str, title: str = "") -> Experience | None:
    """Find a stored job by employer, and by title when both are known."""
    wanted = normalize(employer)
    if not wanted:
        return None
    for job in profile.experiences:
        known = normalize(job.employer)
        same_employer = wanted == known or wanted in known or known in wanted
        if same_employer and (not title or normalize(title) == normalize(job.title)):
            return job
    return None


def add_findings(profile: CandidateProfile, found: Findings, *, source_type: str, location: str, text: str, context: str = "") -> Added:
    """Store every finding that the text proves.

    text is what the user wrote (the CV or the answer) and must contain each quote.
    context is the question they were answering, so a plain "yes" can confirm a skill it named.
    """
    result = Added()
    evidence = f"{context}\n{text}"

    def source(item) -> Source:
        quote = item.quote if contains_quote(text, item.quote) else ""
        return Source(type=source_type, location=item.section or location, quote=quote[:400])

    for item in found.experiences:
        # The locked fields must be the user's exact words, because the CV prints them unchanged.
        if not (_verbatim(evidence, item.employer) and _verbatim(evidence, item.title)):
            if item.employer or item.title:
                result.dropped.append(f"{item.title} at {item.employer}".strip())
            continue
        start, end = clean_date(item.start, evidence), clean_date(item.end, evidence)
        if known := _find_job(profile, item.employer, item.title):
            for name, new in (("start", start), ("end", end)):
                old = getattr(known, name)
                if _dates_conflict(old, new):
                    result.conflicts.append({"experience_id": known.id, "field": name, "old": old, "new": new})
                elif new and not old:
                    setattr(known, name, new)  # fill a blank, never overwrite
            continue
        profile.experiences.append(Experience(employer=item.employer.strip(), title=item.title.strip(), start=start, end=end, source=source(item)))
        result.added += 1

    for item in found.education:
        if not (_verbatim(evidence, item.degree) and _verbatim(evidence, item.institution or item.degree)):
            if item.degree:
                result.dropped.append(item.degree)
            continue
        if any(normalize(d.degree) == normalize(item.degree) and normalize(d.institution) == normalize(item.institution) for d in profile.education):
            continue
        dates = {"start": clean_date(item.start, evidence), "end": clean_date(item.end, evidence)}
        profile.education.append(Education(institution=item.institution.strip(), degree=item.degree.strip(), source=source(item), **dates))
        result.added += 1

    for item in found.certifications:
        if not _verbatim(evidence, item.name):
            if item.name:
                result.dropped.append(item.name)
            continue
        if any(normalize(c.name) == normalize(item.name) for c in profile.certifications):
            continue
        issuer = item.issuer if contains_words(evidence, item.issuer) else ""
        profile.certifications.append(Certification(name=item.name.strip(), issuer=issuer, date=clean_date(item.date, evidence), source=source(item)))
        result.added += 1

    profile.assign_ids()  # jobs need ids before facts can point to them
    for item in found.facts:
        if not item.text.strip() or output_problem(item.text):
            continue  # empty, or a protected attribute that we never store
        proven = contains_quote(text, item.quote) and not missing_numbers(item.text, evidence)
        if item.kind == "skill":
            proven = proven and has_term(evidence, item.text)
        if not proven:
            result.dropped.append(item.text[:120])
            continue
        if any(normalize(f.text) == normalize(item.text) for f in profile.facts):
            continue
        job = _find_job(profile, item.employer)
        profile.facts.append(Fact(kind=item.kind, text=item.text.strip(), experience_id=job.id if job else "", source=source(item)))
        result.added += 1
    profile.assign_ids()
    return result
