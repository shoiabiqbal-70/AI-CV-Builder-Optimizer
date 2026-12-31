"""The Path B change log: what changed between the uploaded CV and the new one, and why."""

from typing import get_args

from app.agents.fact_checker import claims_in
from app.schemas import CandidateProfile, Change, CVDocument, CVDraft, ExtraKind
from app.text_match import normalize


def build_change_log(profile: CandidateProfile, draft: CVDraft, document: CVDocument) -> list[Change]:
    """Compare each printed line with the facts behind it."""
    # Everything a line can cite. Jobs and degrees have no "text", so their CV line is used instead.
    facts = {i.id: i for i in [*profile.facts, *profile.experiences, *profile.education, *profile.certifications, *profile.extras]}
    printed = {line.text for section in document.sections for line in section.lines}
    printed |= {b.text for section in document.sections for entry in section.entries for b in entry.bullets}
    changes, used = [], set()
    for claim_id, line, _ in claims_in(draft):
        if line.text not in printed:
            continue  # rejected, or trimmed to fit two pages
        used.update(line.fact_ids)
        if claim_id.startswith("skill."):
            continue  # skills are summed up in one entry below
        section = {"summary": "Summary", "project": "Projects"}.get(claim_id.split(".")[0], "Experience")
        cited = [facts[i] for i in line.fact_ids if i in facts]
        before = " ".join(f.source.quote or getattr(f, "text", "") or getattr(f, "title", "") for f in cited if f.source.type == "cv")
        if not before:
            kind = "added"  # it rests on an interview answer or an edit
        elif normalize(before).strip(" .-•") == normalize(line.text).strip(" .-•"):
            kind = "kept"
        else:
            kind = "reworded"
        default = {"added": "Based on what you told us in the interview.", "kept": "Already clear and relevant.", "reworded": "Reworded for this job."}
        changes.append(Change(type=kind, section=section, before=before, after=line.text, reason=line.reason or default[kind]))

    written = {line.text for _, line, _ in claims_in(draft)}
    for bullet in [b for section in document.sections if section.name == "experience" for entry in section.entries for b in entry.bullets if b.text not in written]:
        used.update(bullet.fact_ids)
        changes.append(Change(type="kept", section="Experience", before=bullet.text, after=bullet.text, reason="Kept in your own words."))

    if skills := [s.text for s in draft.skills if s.text in printed]:
        changes.append(Change(type="reordered", section="Skills", after=", ".join(skills), reason="The skills this job asks for now come first."))
    copied = [s.title for s in document.sections if s.name in get_args(ExtraKind)]
    if copied:
        changes.append(Change(type="kept", section="Other sections", after=", ".join(copied), reason="Copied exactly as you entered them."))
    left_out = "Less relevant to this job, or cut to keep the CV short."
    if profile.hidden_sections:
        left_out = "You turned its section off, or it is less relevant to this job."
    order = " → ".join(section.title for section in document.sections)
    changes.append(Change(type="reordered", section="Section order", after=order, reason="The strongest sections for this job come first."))
    for fact in profile.facts:
        if fact.source.type == "cv" and fact.id not in used:
            changes.append(Change(type="removed", section="Left out", before=fact.text, reason=left_out))
    return changes
