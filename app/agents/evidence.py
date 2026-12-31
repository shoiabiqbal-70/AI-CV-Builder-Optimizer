"""Checks what an agent says it found against the user's real words, then stores it as facts.

Both the CV Parser and the Interviewer pass their findings through here. A model can misread a CV,
so nothing becomes a fact until code has found it in the source text.
"""

import re
from dataclasses import dataclass, field

from app.guardrails import find_injection, output_problem
from app.schemas import (
    INLINE_SECTIONS,
    SECTION_TITLES,
    CandidateProfile,
    Certification,
    Education,
    Experience,
    Extra,
    ExtraKind,
    Fact,
    Findings,
    FoundCertification,
    FoundEducation,
    FoundExperience,
    FoundFact,
    Source,
)
from app.text_match import contains_quote, contains_words, has_term, missing_numbers, normalize, shows_skill, skills_in, squeeze

_PRESENT = {"present", "current", "currently", "now", "today", "ongoing", "still", "date"}
# Words that name a qualification. "I studied statistics" has none, so it is a subject and not a degree.
_QUALIFICATION = r"\b(b\.?\s?(sc|a|e|eng|com|tech|ed|ba|s)|m\.?\s?(sc|a|eng|phil|ba|s|ed)|ph\.?\s?d|bachelor|master|doctor|degree|diploma|certificate|bootcamp|a[- ]levels?|gcses?|matric|intermediate|high school|hnd|llb|llm|mbbs)"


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
    """Keep a date only if the user wrote it. "now" and "still work there" become "Present"."""
    value = value.strip()
    if not re.search(r"\d", value) and set(re.findall(r"[a-z]+", normalize(value))) & _PRESENT:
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


def _jobs_at(profile: CandidateProfile, employer: str) -> list[Experience]:
    """Every stored job at one employer."""
    wanted = normalize(employer)
    return [j for j in profile.experiences if wanted and (wanted in normalize(j.employer) or normalize(j.employer) in wanted)]


def _find_job(profile: CandidateProfile, employer: str, title: str) -> Experience | None:
    """Find a stored job by employer and title."""
    return next((j for j in _jobs_at(profile, employer) if normalize(title) == normalize(j.title)), None)


def _job_starts(profile: CandidateProfile, text: str) -> dict[str, int]:
    """Where each job begins in a CV: the place where its title, employer and start date sit closest together."""
    page, starts = squeeze(text), {}
    for job in profile.experiences:
        title = squeeze(job.title)
        near = [[m.start() for m in re.finditer(re.escape(squeeze(v)), page)] for v in (job.employer, job.start) if squeeze(v)]
        spots = [m.start() for m in re.finditer(re.escape(title), page)] if title else []
        if spots:
            starts[job.id] = min(spots, key=lambda s: sum(min((abs(p - s) for p in places), default=0) for places in near))
    return starts


def _owner(profile: CandidateProfile, item: FoundFact, text: str, starts: dict[str, int]) -> str:
    """The id of the job a fact belongs to, or "" if that is unclear. It never guesses between two jobs."""
    jobs = _jobs_at(profile, item.employer)
    if len(jobs) < 2:
        return jobs[0].id if jobs else ""
    place = squeeze(text).find(squeeze(item.quote)) if item.kind != "skill" else -1
    above = [j for j in jobs if j.id in starts and starts[j.id] <= place]
    if above and len(starts) == len(profile.experiences):
        return max(above, key=lambda j: starts[j.id]).id  # in a CV, a bullet belongs to the job above it
    same_title = [j for j in jobs if item.title and normalize(item.title) == normalize(j.title)]
    return same_title[0].id if len(same_title) == 1 else ""


_EXTRA_HEADINGS: dict[str, ExtraKind] = {
    "soft skills": "soft_skills", "interpersonal skills": "soft_skills",
    "courses": "courses", "training": "courses", "trainings": "courses", "workshops": "courses",
    "awards": "awards", "honors": "awards", "honours": "awards", "scholarships": "awards", "prizes": "awards",
    "conferences": "conferences", "conference": "conferences", "talks": "conferences", "presentations": "conferences",
    "publications": "publications", "papers": "publications",
    "memberships": "memberships", "professional memberships": "memberships", "affiliations": "memberships",
    "volunteering": "volunteering", "volunteer work": "volunteering", "volunteer experience": "volunteering",
    "interests": "interests", "hobbies": "interests",
}  # fmt: skip


def extra_kind(heading: str) -> ExtraKind | None:
    """The extra section a CV heading means: "Honours & Awards" is awards. None for any other heading."""
    parts = [p.strip(" :") for p in re.split(r"\band\b|[&/,]", heading.lower())]
    kinds = [_EXTRA_HEADINGS.get(" ".join(p.split())) for p in parts if p]
    return kinds[0] if kinds and all(kinds) else None


_BULLET = re.compile(r"^\s*[-•*▪●◦‣·–]\s*(?=\w)")
_WORK_HEADING = re.compile(r"^(work|professional|employment|career|relevant)?\s*(experience|history|employment)$")
_OTHER_HEADING = re.compile(
    r"^(summary|profile|about me|objective|(technical |key |core )?skills|education|academic background|projects|personal projects|certifications?|certificates|"
    r"courses|training|languages|interests|hobbies|awards|achievements|publications|references|volunteering|volunteer (work|experience))$"
)


def add_missed_bullets(profile: CandidateProfile, text: str) -> int:
    """Store the job bullets of a CV that the model skipped, in the user's own words. Returns how many."""
    starts = _job_starts(profile, text)
    known = [squeeze(f.source.quote) for f in profile.facts if f.kind != "skill"]
    place, in_work, bullets = 0, False, []  # bullets holds [position, text]
    for line in text.splitlines():
        name = normalize(line).rstrip(":")
        if _OTHER_HEADING.match(name) or _WORK_HEADING.match(name) or extra_kind(line):
            in_work = bool(_WORK_HEADING.match(name))
        elif in_work and _BULLET.match(line):
            bullets.append([place, _BULLET.sub("", line).strip()])
        elif in_work and bullets and line.strip()[:1].islower() and place == bullets[-1][0] + len(squeeze(bullets[-1][1])):
            bullets[-1][1] += " " + line.strip()  # the rest of a bullet that wrapped onto a new line
        place += len(squeeze(line))
    added = 0
    for position, words in bullets:
        short = squeeze(words)
        above = [i for i, start in starts.items() if start <= position]
        if not above or not short or output_problem(words) or any(short in k or (k and k in short) for k in known):
            continue
        job = max(above, key=lambda i: starts[i])
        profile.facts.append(Fact(kind="responsibility", text=words, experience_id=job, source=Source(type="cv", location="Experience", quote=words[:400])))
        known.append(short)
        added += 1
    profile.assign_ids()
    return added


def _is_heading(line: str) -> bool:
    """True for a known CV heading, and for a short line in capitals or with a colon at the end."""
    name = normalize(line).rstrip(":")
    if _OTHER_HEADING.match(name) or _WORK_HEADING.match(name) or extra_kind(line):
        return True
    return not _BULLET.match(line) and len(line.split()) <= 4 and (line.strip().endswith(":") or (line.isupper() and not re.search(r"\d", line)))


def _add_extras(profile: CandidateProfile, text: str) -> int:
    """Copy awards, conferences, interests and so on from a CV, word for word. No model is involved, so none can skip or improve one."""
    kind, entries = None, []  # entries holds [kind, title, detail, title is a bullet]
    for line in text.splitlines():
        words = " ".join(_BULLET.sub("", line).split())
        bullet = bool(_BULLET.match(line))
        if not words:
            continue
        if _is_heading(line):
            kind = extra_kind(line)
        elif kind in INLINE_SECTIONS:
            entries += [[kind, part.strip(" ."), "", bullet] for part in re.split(r"[,;|•]", words) if part.strip(" .")]
        elif kind:
            last = entries[-1] if entries and entries[-1][0] == kind else None
            if last and words[0].islower():  # the rest of a line that wrapped
                last[2 if last[2] else 1] += " " + words
            elif last and bullet and not last[3]:  # a bullet under "Tutor | Leeds Library | 2019"
                last[2] = f"{last[2]} {words}".strip()
            else:
                entries.append([kind, words, "", bullet])
    added = 0
    for kind, title, detail, _ in entries:
        whole = f"{title} {detail}"
        stored = [e.employer for e in profile.experiences] if kind == "volunteering" else [c.name for c in profile.certifications] if kind == "courses" else []
        known = any(x.kind == kind and normalize(x.title) == normalize(title) for x in profile.extras) or any(contains_words(whole, name) for name in stored if name)
        # "[EMAIL]" stands for a hidden detail, so such a line cannot be printed.
        if known or "[" in whole or len(title) > 300 or len(detail) > 600 or len(profile.extras) >= 100 or output_problem(whole) or find_injection(whole):
            continue
        quote = f"{title} {detail}".strip()[:400]
        profile.extras.append(Extra(kind=kind, title=title, detail=detail, source=Source(type="cv", location=SECTION_TITLES[kind], quote=quote)))
        added += 1
    return added


def _is_in_extras(profile: CandidateProfile, item: FoundFact) -> bool:
    """True if a fact from the model repeats a line that already has its own section. A skill named in a course stays a skill."""
    kind = extra_kind(item.section)
    if not kind or not item.quote or (item.kind == "skill" and kind != "soft_skills"):
        return False
    page = squeeze(" ".join(f"{x.title} {x.detail}" for x in profile.extras if x.kind == kind))
    return squeeze(re.sub(r"[,;|•]", " ", item.quote)) in squeeze(re.sub(r"[,;|•]", " ", page)) if page else False


_DENIAL = re.compile(r"\b(?:not|no|never|none|without|neither|nor|cannot|\w+n['’]?t)\b", re.IGNORECASE)


def _whole_sentence(profile: CandidateProfile, text: str, quote: str) -> str:
    """The full sentence around a quote, because a model may split one sentence into two facts that need each other.

    The short quote stays if the sentence denies something or names two employers, since it could then prove too much.
    """
    sentence = next((s.strip() for s in re.split(r"(?<=[.!?])\s+|\n", text) if quote and contains_quote(s, quote)), "")
    employers = {normalize(e.employer) for e in profile.experiences if e.employer and contains_words(sentence, e.employer)}
    return quote if not sentence or len(sentence) > 400 or len(employers) > 1 or _DENIAL.search(sentence) else sentence


def add_findings(profile: CandidateProfile, found: Findings, *, source_type: str, location: str, text: str, context: str = "") -> Added:
    """Store every finding that the text proves.

    text is what the user wrote (the CV or the answer) and must contain each quote.
    context is the question they were answering, so a plain "yes" can confirm a skill it named.
    """
    result = Added()
    evidence = f"{context}\n{text}"

    def source(item: FoundExperience | FoundEducation | FoundCertification | FoundFact) -> Source:
        """Say where an item came from, with its quote if the text really contains it."""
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
        no_school = normalize(item.institution) in ("", "university", "college", "school")  # "at university" names no school
        if no_school and not any(dates.values()) and not re.search(_QUALIFICATION, normalize(item.degree)):
            result.dropped.append(item.degree)
            continue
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
    starts = _job_starts(profile, text) if source_type == "cv" else {}
    if source_type == "cv":
        result.added += _add_extras(profile, text)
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
        if source_type == "cv" and _is_in_extras(profile, item):
            continue  # code has already copied this line into its own section
        owner = _owner(profile, item, text, starts)
        origin = source(item)
        if source_type == "interview":
            origin.quote = _whole_sentence(profile, text, origin.quote)
        profile.facts.append(Fact(kind=item.kind, text=item.text.strip(), experience_id=owner, source=origin))
        result.added += 1
    profile.assign_ids()
    return result


_WISH = re.compile(r"\b(want|hope|wish|would like|i'd like|i'd love|would love|interested|plan to|going to|if i|learn)\b|\?")


def _about_the_user(words: str, known: list[str]) -> bool:
    """True for "I" and "we", and for "the booking system ..." once the user has said the booking system is theirs."""
    subject = re.match(r"(?:the|this|my|our) (\w+ \w+)", words)
    return bool(re.search(r"\b(i|we)\b", words) or (subject and any(subject[1] in normalize(k) for k in known)))


def add_missed_skills(profile: CandidateProfile, text: str, *, location: str, asked_about: str = "") -> Added:
    """Store a sentence in which the user says they have a skill, if the model left that skill out.

    The fact is the user's own sentence, so nothing is added to what they said. Denials, wishes and
    sentences that are not about the user are left alone.
    """
    result = Added()
    for sentence in (s.strip() for s in re.split(r"(?<=[.!?])\s+|\n", text)):
        words = normalize(sentence)
        known = list(profile.evidence().values())
        if not _about_the_user(words, known) or _WISH.search(words) or len(sentence) > 400 or find_injection(sentence):
            continue
        skills = [s for s in skills_in(sentence, [asked_about] if asked_about else None) if shows_skill(sentence, s)]
        if all(any(shows_skill(fact, s) for fact in known) for s in skills):
            continue  # nothing is missing
        employers = [e.employer for e in profile.experiences if contains_words(sentence, e.employer)]
        fact = FoundFact(kind="responsibility", text=sentence, quote=sentence, employer=employers[0] if len(set(employers)) == 1 else "")
        result.added += add_findings(profile, Findings(facts=[fact]), source_type="interview", location=location, text=sentence).added
    return result


_DATE = r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? )?(?:19|20)\d{2}"
_PERIOD = re.compile(rf"\b(?P<start>{_DATE}) ?(?:to|until|till|-) ?(?P<end>{_DATE}|present|now|today)\b|\bsince (?P<since>{_DATE})", re.IGNORECASE)


# One date alone: "I started there in 2020", "I left in 2024". Only words about the job itself may stand
# before the date, so "I started learning Python in 2020" says nothing about the job.
_JOB_WORDS = r"(?: (?:there|here|work|working|(?:the|this|that|my) (?:job|role|position)|as an? [a-z -]{2,40}?))*,?"
_STARTED = re.compile(rf"(?:\bi (?:first |only |actually |officially )?(?:started|began|joined)|\b(?:worked|working|work|was|am|been)(?: an? [a-z -]{{2,40}}?)?{_JOB_WORDS} starting){_JOB_WORDS}(?: (?:in|on|from))? (?P<date>{_DATE})\b", re.IGNORECASE)
_LEFT = re.compile(rf"\bi (?:left|quit|resigned|stopped working){_JOB_WORDS}(?: (?:in|on))? (?P<date>{_DATE})\b", re.IGNORECASE)


def _job_meant(profile: CandidateProfile, sentence: str, text: str) -> Experience | None:
    """The job a sentence is about: the one it names, or the only one that "there" or "I started" can mean."""
    named = [e for e in profile.experiences if e.employer and contains_words(sentence, e.employer)]
    if named:
        return named[0] if len(named) == 1 else None
    if not re.search(r"\b(there|here)\b|\b(?:the|this|that|my) (?:job|role|position)\b", sentence, re.IGNORECASE):
        return None
    named = [e for e in profile.experiences if e.employer and contains_words(text, e.employer)] or profile.experiences
    return named[0] if len(named) == 1 else None


def _dates_said(sentence: str, employer: str) -> dict[str, str]:
    """The start and the end that a sentence gives for a job. A date it does not give is an empty string."""
    sentence = re.sub(r"[‐-―]", "-", sentence)
    if period := _PERIOD.search(sentence):
        return {"start": period["start"] or period["since"], "end": clean_date(period["end"], sentence) if period["end"] else ""}
    # "I joined Aspen Robotics in 2020" and "I started at Aspen Robotics in 2020" become "I joined there in 2020".
    sentence = re.sub(rf"\b(?:(?:at|with|for) )?{re.escape(employer)}(?!\w)", "there", sentence, flags=re.IGNORECASE)
    started, left = _STARTED.search(sentence), _LEFT.search(sentence)
    return {"start": started["date"] if started else "", "end": left["date"] if left else ""}


def dates_that_disagree(profile: CandidateProfile, text: str) -> list[dict]:
    """Find a sentence that gives a known job other dates than before. The user is then asked which date is right.

    A period that lies inside the job, with another start and another end, is more likely a project, so it is ignored.
    """
    clashes = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n", text):
        job = _job_meant(profile, sentence, text)
        if not job:
            continue
        found = [
            {"experience_id": job.id, "field": name, "old": getattr(job, name), "new": new}
            for name, new in _dates_said(sentence, job.employer).items()
            if new and _dates_conflict(getattr(job, name), new)
        ]
        if len(found) == 1 and found[0] not in clashes:
            clashes += found
    return clashes
