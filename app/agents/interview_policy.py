"""Decides what to ask next and when to stop. Plain code, so the limits always hold.

The Interviewer agent words the questions and reads the answers. It cannot extend the interview.
"""

import re
from typing import Literal

from pydantic import BaseModel, Field

from app.config import Settings
from app.schemas import CandidateProfile, GapAnalysis, JobProfile
from app.text_match import has_term

Mode = Literal["new", "follow_up", "transferable"]


class Topic(BaseModel):
    """Something the CV needs to know about."""

    id: str
    kind: Literal["work_history", "other_jobs", "requirement", "education", "results", "nice_to_have", "projects", "duties", "dates", "conflict"]
    label: str
    status: Literal["open", "done", "gap", "skipped"] = "open"
    follow_ups: int = 0
    off_topic: int = 0
    detail: dict = Field(default_factory=dict)  # used by the dates and conflict topics


class Interview(BaseModel):
    """The interview's saved state."""

    limit: int
    topics: list[Topic] = Field(default_factory=list)
    asked: int = 0
    current_id: str = ""
    current_mode: Mode = "new"
    question: str = ""
    notice: str = ""
    repeat: bool = False  # ask about the current topic again, in current_mode
    transferable_used: int = 0
    finished: bool = False
    transcript: list[dict] = Field(default_factory=list)

    @property
    def current(self) -> Topic | None:
        """The topic of the question on screen."""
        return next((t for t in self.topics if t.id == self.current_id), None)


def _dates_topic(profile: CandidateProfile, experience_id: str) -> Topic:
    """A question about one job's missing dates."""
    job = next(e for e in profile.experiences if e.id == experience_id)
    return Topic(id=f"dates:{job.id}", kind="dates", label=f"{job.title} at {job.employer}", detail={"experience_id": job.id})


def _jobs_without_dates(profile: CandidateProfile) -> list[str]:
    """The ids of jobs that lack a start or an end."""
    return [e.id for e in profile.experiences if not e.start or not e.end]


def plan_build(job: JobProfile, settings: Settings) -> Interview:
    """Path A. Work history comes first, because every later answer needs a job to belong to."""
    musts = [Topic(id=f"must:{s.name}", kind="requirement", label=s.name) for s in job.must_have]
    first, later = musts[:4], musts[4:6]
    topics = [
        Topic(id="work_history", kind="work_history", label="your most recent job: employer, job title and dates"),
        Topic(id="other_jobs", kind="other_jobs", label="any earlier jobs: employer, job title and dates"),
        *first,
        Topic(id="education", kind="education", label="your highest qualification: degree, institution and dates"),
        *later,
        Topic(id="results", kind="results", label="a result you are proud of at work or in a project"),
    ]
    if len(musts) > 6:  # group the rest into one question instead of dropping them
        names = ", ".join(t.label for t in musts[6:])
        topics.insert(-1, Topic(id="must:rest", kind="nice_to_have", label=f"any of these: {names}"))
    if job.nice_to_have:
        names = ", ".join(s.name for s in job.nice_to_have[:6])
        topics.append(Topic(id="nice_to_have", kind="nice_to_have", label=f"any of these: {names}"))
    return Interview(limit=settings.max_questions_build, topics=topics)


def plan_optimize(gaps: GapAnalysis, profile: CandidateProfile, settings: Settings) -> Interview:
    """Path B. Ask only about must-haves the user may have forgotten, and dates the CV leaves out."""
    topics = [_dates_topic(profile, i) for i in _jobs_without_dates(profile)[:2]]
    topics += [
        Topic(id=f"must:{g.requirement}", kind="requirement", label=g.requirement)
        for g in gaps.items
        if g.importance == "must_have" and g.status != "matched" and g.worth_asking
    ]
    return Interview(limit=settings.max_questions_optimize, topics=topics)


def choose_next(interview: Interview) -> tuple[Topic, Mode] | None:
    """Return the next topic and how to ask about it, or None when the interview is over."""
    if interview.finished or interview.asked >= interview.limit:
        return None  # the hard stop
    if interview.repeat and interview.current:
        return interview.current, interview.current_mode
    waiting = next((t for t in interview.topics if t.status == "open"), None)
    return (waiting, "new") if waiting else None


def after_answer(interview: Interview, profile: CandidateProfile, quality: str, added: int, conflicts: list[dict], settings: Settings) -> None:
    """Update the plan after one answer. Every branch either closes the topic or uses up a limited retry."""
    topic, mode = interview.current, interview.current_mode
    interview.repeat, interview.notice, interview.current_mode = False, "", "new"
    if topic is None:
        return

    if quality == "off_topic":
        topic.off_topic += 1
        if topic.off_topic == 1:  # one gentle nudge, then move on
            interview.repeat, interview.current_mode = True, mode
            interview.notice = "I can only help with your CV, so let's come back to the question."
        else:
            topic.status = "skipped"
    elif quality == "refused":
        topic.status = "skipped"
        interview.notice = "That's fine, we'll leave it out."
    elif quality == "no_experience":
        if topic.kind == "requirement" and mode != "transferable":
            topic.status = "gap"
            if topic.label not in profile.confirmed_gaps:
                profile.confirmed_gaps.append(topic.label)
            # Accept the answer, then ask once about related experience, within a small budget.
            if interview.transferable_used < settings.max_transferable_questions:
                interview.transferable_used += 1
                interview.repeat, interview.current_mode = True, "transferable"
        elif topic.kind == "work_history":
            topic.status = "skipped"
            for other in interview.topics:
                if other.kind == "other_jobs":  # no job at all, so ask about projects instead
                    other.kind, other.label = "projects", "projects, internships or volunteer work"
        elif topic.status == "open":
            topic.status = "skipped"
            _record_gaps(profile, topic.detail.get("skills", []))
    elif quality == "vague" and mode != "transferable" and topic.follow_ups < settings.max_follow_ups_per_topic:
        topic.follow_ups += 1
        interview.repeat, interview.current_mode = True, "follow_up"
    elif topic.status == "open":
        topic.status = "done" if added or quality == "clear" else "skipped"

    _add_new_topics(interview, profile, conflicts)
    _close_answered_topics(interview, profile)
    _stop_asking_skill_by_skill(interview, profile, settings)


def _record_gaps(profile: CandidateProfile, skills: list[str]) -> None:
    """Remember what the user said they do not have."""
    profile.confirmed_gaps += [s for s in skills if s not in profile.confirmed_gaps]


def close_named_gaps(interview: Interview, profile: CandidateProfile, answer: str) -> None:
    """"I have never used AWS, Kubernetes or Terraform" answers three questions, so do not ask the other two."""
    if re.search(r"\b(but|however|although|though|only|except|instead)\b", answer, re.IGNORECASE):
        return  # it may also say what they do have
    denied = [s for s in re.split(r"(?<=[.!?])\s+", answer) if re.search(r"\b(never|not|no|none|don't|haven't)\b", s.replace("’", "'"), re.IGNORECASE)]
    for topic in interview.topics:
        if topic.kind == "requirement" and topic.status == "open" and has_term(" ".join(denied), topic.label):
            topic.status = "gap"
            _record_gaps(profile, [topic.label])


def _stop_asking_skill_by_skill(interview: Interview, profile: CandidateProfile, settings: Settings) -> None:
    """When most answers are "no", ask about the other skills together and about the user's real work instead."""
    skills = [t for t in interview.topics if t.kind == "requirement"]
    gaps, found = (sum(t.status == s for t in skills) for s in ("gap", "done"))
    if gaps < settings.max_separate_gaps or gaps <= found or any(t.id in ("duties", "must:grouped") for t in interview.topics):
        return
    new = []
    if profile.experiences and any(t.kind == "work_history" for t in interview.topics):  # in Path B the CV already says this
        new.append(Topic(id="duties", kind="duties", label="your main tasks in your most recent job, the tools you use and any numbers, such as team size"))
    waiting = [t for t in skills if t.status == "open" and not (interview.repeat and t.id == interview.current_id)]
    if len(waiting) > 1:
        for topic in waiting:
            topic.status = "skipped"
        names = [t.label for t in waiting]
        new.append(Topic(id="must:grouped", kind="nice_to_have", label=f"any of these: {', '.join(names)}", detail={"skills": names}))
    interview.topics = new + interview.topics


def _add_new_topics(interview: Interview, profile: CandidateProfile, conflicts: list[dict]) -> None:
    """Put questions about conflicting or missing dates at the front of the queue."""
    known = {t.id for t in interview.topics}
    new = []
    for clash in conflicts:
        topic_id = f"conflict:{clash['experience_id']}:{clash['field']}"
        if topic_id not in known:
            job = next(e for e in profile.experiences if e.id == clash["experience_id"])
            new.append(Topic(id=topic_id, kind="conflict", label=f"{job.title} at {job.employer}", detail=clash))
    asked_dates = sum(t.kind == "dates" for t in interview.topics)
    for job_id in _jobs_without_dates(profile)[: max(0, 2 - asked_dates)]:
        if f"dates:{job_id}" not in known:
            new.append(_dates_topic(profile, job_id))
    interview.topics = new + interview.topics


def _close_answered_topics(interview: Interview, profile: CandidateProfile) -> None:
    """Never ask about a skill the user has already mentioned while answering something else."""
    everything = "\n".join(f.text for f in profile.facts)
    for topic in interview.topics:
        waiting_for_detail = interview.repeat and topic.id == interview.current_id
        if topic.kind == "requirement" and topic.status == "open" and not waiting_for_detail and has_term(everything, topic.label):
            topic.status = "done"
