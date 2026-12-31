"""The CV as plain text for application forms, and as JSON Resume (jsonresume.org) for other tools."""

import json
import re
from typing import Any

from app.schemas import INLINE_SECTIONS, CandidateProfile, CVDocument, CVEntry

_MONTHS = {name: n for n, name in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


def to_text(document: CVDocument) -> str:
    """Plain text that survives being pasted into any form."""
    contact = document.contact
    parts = [contact.name, " | ".join(d for d in (contact.email, contact.phone, contact.location, *contact.links) if d), contact.personal_details]
    for section in document.sections:
        parts += ["", section.title.upper()]
        texts = [line.text for line in section.lines]
        if section.name in INLINE_SECTIONS:
            parts.append(", ".join(texts))
        elif section.name == "summary":
            parts.append(" ".join(texts))
        else:
            parts += [f"- {text}" for text in texts]
        for entry in section.entries:
            parts.append(" | ".join(t for t in (entry.heading, entry.subheading, entry.dates) if t))
            parts += [f"- {bullet.text}" for bullet in entry.bullets]
    return "\n".join(p for i, p in enumerate(parts) if p or i > 2).strip() + "\n"


def iso_date(text: str) -> str:
    """Turn "Mar 2021" into "2021-03". Returns an empty string for "Present" or anything unclear."""
    year = re.search(r"\b(?:19|20)\d{2}\b", text)
    if not year:
        return ""
    month = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", text.lower())
    return f"{year[0]}-{_MONTHS[month[1]]:02d}" if month else year[0]


def to_json_resume(document: CVDocument, profile: CandidateProfile) -> str:
    """Follow the JSON Resume schema. Empty fields are left out."""

    def clean(value: Any) -> Any:
        """Remove empty values at every level."""
        if isinstance(value, dict):
            return {k: c for k, v in value.items() if (c := clean(v)) not in ("", [], {}, None)}
        return [clean(v) for v in value] if isinstance(value, list) else value

    contact, sections = document.contact, {s.name: s for s in document.sections}

    def lines(name: str) -> list[str]:
        """The text lines of one section."""
        return [line.text for line in sections[name].lines] if name in sections else []

    def entries(name: str) -> list:
        """The jobs, degrees or certificates of one section."""
        return sections[name].entries if name in sections else []

    def note(entry: CVEntry) -> str:
        """The description under an entry."""
        return " ".join(b.text for b in entry.bullets)

    # The printed entry holds the checked bullets; the profile holds the dates one by one.
    jobs, degrees = {e.id: e for e in profile.experiences}, {d.id: d for d in profile.education}
    work = []
    for entry in entries("experience"):
        job = jobs.get(entry.fact_ids[0]) if entry.fact_ids else None
        dates = {"startDate": iso_date(job.start), "endDate": iso_date(job.end)} if job else {}
        work.append({"name": entry.subheading, "position": entry.heading, **dates, "highlights": [b.text for b in entry.bullets]})
    study = []
    for entry in entries("education"):
        degree = degrees.get(entry.fact_ids[0]) if entry.fact_ids else None
        dates = {"startDate": iso_date(degree.start), "endDate": iso_date(degree.end)} if degree else {}
        study.append({"institution": entry.subheading, "studyType": entry.heading, **dates})
    links = [link if link.startswith("http") else f"https://{link}" for link in contact.links if link.strip()]
    resume = {
        "$schema": "https://raw.githubusercontent.com/jsonresume/resume-schema/v1.0.0/schema.json",
        "basics": {
            "name": contact.name,
            "email": contact.email,
            "phone": contact.phone,
            "url": links[0] if links else "",
            "summary": " ".join(lines("summary")),
            "location": {"address": contact.location},
        },
        "work": work,
        "education": study,
        "certificates": [{"name": e.heading, "issuer": e.subheading, "date": iso_date(e.dates)} for e in entries("certifications")],
        "skills": [{"name": text} for text in lines("skills") + lines("soft_skills")],
        "languages": [{"language": x.name, "fluency": x.level} for x in profile.languages] if "languages" in sections else [],
        "projects": [{"name": f"Project {n}", "description": text} for n, text in enumerate(lines("projects"), 1)],
        "awards": [{"title": e.heading, "awarder": e.subheading, "date": iso_date(e.dates), "summary": note(e)} for e in entries("awards")],
        "publications": [{"name": e.heading, "publisher": e.subheading, "releaseDate": iso_date(e.dates), "summary": note(e)} for e in entries("publications")],
        "volunteer": [{"position": e.heading, "organization": e.subheading, "startDate": iso_date(e.dates), "summary": note(e)} for e in entries("volunteering")],
        "interests": [{"name": text} for text in lines("interests")],
        "references": [{"name": e.heading, "reference": " | ".join(t for t in (e.subheading, note(e)) if t)} for e in entries("references")],
        # The standard has no place for these three, but it allows extra keys.
        **{name: [{"name": e.heading, "organization": e.subheading, "date": e.dates, "summary": note(e)} for e in entries(name)] for name in ("courses", "conferences", "memberships")},
    }
    return json.dumps(clean(resume), indent=2, ensure_ascii=False)
