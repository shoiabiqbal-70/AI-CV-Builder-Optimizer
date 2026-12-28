"""Agent 3: compares the job with the facts, words the questions and reads the answers."""

import re

from app.agents.base import Agent
from app.agents.evidence import Added, add_findings, add_missed_skills, clean_date, dates_that_disagree
from app.agents.interview_policy import Mode, Topic
from app.guardrails import find_injection, output_problem
from app.schemas import AnswerFindings, CandidateProfile, GapAnalysis, GapItem, JobProfile, Question
from app.text_match import shows_skill

_NO = re.compile(r"^\s*(no|nope|none|never|n/a|not really|i don'?t|i do not|i have not|i haven'?t)\b[^.!?]{0,60}[.!?]?\s*$", re.IGNORECASE)

# Only a whole answer counts. "I have never had a job, but I volunteered" holds a fact, so the model reads it.
_NEVER_WORKED = re.compile(
    r"^\s*(?:no,?\s+)?i(?:'ve| have)?(?: never| not|n't|haven't| haven't) (?:(?:had|held) (?:a|any) (?:\w+ ){0,2}(?:jobs?|work|position)|worked)(?: before| yet)?[.!]?\s*$",
    re.IGNORECASE,
)


class Interviewer(Agent):
    """Finds what is missing and collects it. When to stop is decided by interview_policy.py."""

    name = "Interviewer"

    async def analyze_gaps(self, job: JobProfile, profile: CandidateProfile) -> GapAnalysis:
        """Compare requirements with facts. Exact matches are found by code; the model judges the rest."""
        evidence = profile.evidence()
        items, unclear = [], []
        for importance, skills in (("must_have", job.must_have), ("nice_to_have", job.nice_to_have)):
            for skill in skills:
                ids = [i for i, text in evidence.items() if shows_skill(text, skill.name, skill.synonyms)]
                item = GapItem(requirement=skill.name, importance=importance, status="matched" if ids else "missing", evidence_ids=ids)
                items.append(item)
                if not ids:
                    unclear.append(item)
        if unclear:
            payload = {"requirements": [i.model_dump(include={"requirement", "importance"}) for i in unclear], "facts": evidence}
            judged = {g.requirement.lower(): g for g in (await self.ask("gap_analysis", payload, GapAnalysis)).items}
            for item in unclear:
                if answer := judged.get(item.requirement.lower()):
                    item.evidence_ids = [i for i in answer.evidence_ids if i in evidence]  # ignore invented ids
                    # A status without evidence is not believed.
                    item.status = answer.status if item.evidence_ids else "missing"
                    item.note, item.worth_asking = answer.note, answer.worth_asking
        return GapAnalysis(items=items)

    async def word_question(self, topic: Topic, mode: Mode, job: JobProfile, profile: CandidateProfile, last_answer: str) -> str:
        """Return the text of the next question."""
        # Date questions have exact options, so code writes them.
        if topic.kind == "conflict":
            when = "start" if topic.detail["field"] == "start" else "end"
            return f"I have two {when} dates for {topic.label}: {topic.detail['old']} and {topic.detail['new']}. Which one is correct?"
        if topic.kind == "dates":
            return f"When did you start and finish as {topic.label}? A month and year is enough, or say you still work there."
        # Code asks about past jobs too. A model once asked for the job the user is applying for instead.
        if topic.kind == "work_history" and mode == "new":
            return "What is your current or most recent job? Please give the employer, your job title, and when you started and finished. If you have never had a job, just say so."
        if topic.kind == "other_jobs" and mode == "new":
            return "Did you have any jobs before that? For each one, please give the employer, your job title and the dates."
        payload = {
            "topic": topic.label,
            "mode": mode,
            "applying_for": job.title if topic.kind in ("requirement", "nice_to_have") else "",
            "known_facts": [f.text for f in profile.facts][-25:],
            "last_answer": last_answer if mode != "new" else "",
        }
        question = (await self.ask("interviewer_ask", payload, Question)).question.strip()
        if not question or len(question) > 400 or output_problem(question):
            question = f"Can you tell me about {topic.label}?"  # a safe fallback
        return question

    async def read_answer(self, topic: Topic, question: str, answer: str, number: int, profile: CandidateProfile) -> tuple[str, Added]:
        """Store the facts in one answer. Returns its quality and what was added."""
        if find_injection(answer):
            return "off_topic", Added()  # never reaches a model
        if topic.kind == "conflict":
            return self._settle_conflict(topic, answer, profile), Added()
        if _NO.match(answer) or (topic.kind == "work_history" and _NEVER_WORKED.match(answer.replace("’", "'"))):
            return "no_experience", Added()
        payload = {
            "question": question,
            "answer": answer,
            "known_jobs": [{"employer": e.employer, "title": e.title} for e in profile.experiences],
        }
        found = await self.ask("interviewer_extract", payload, AnswerFindings)
        if topic.kind == "dates":
            return self._fill_dates(topic, found, answer, profile), Added()
        added = add_findings(profile, found, source_type="interview", location=f"Answer {number}", text=answer, context=question)
        # The model sometimes skips a sentence, so code looks for skills and dates it left out.
        if found.quality in ("clear", "vague"):
            asked_about = topic.label if topic.kind == "requirement" else ""
            added.added += add_missed_skills(profile, answer, location=f"Answer {number}", asked_about=asked_about).added
        known = {(c["experience_id"], c["field"]) for c in added.conflicts}
        added.conflicts += [c for c in dates_that_disagree(profile, answer) if (c["experience_id"], c["field"]) not in known]
        return found.quality, added

    @staticmethod
    def _settle_conflict(topic: Topic, answer: str, profile: CandidateProfile) -> str:
        """Use the date the user picked. If they picked neither or both, ask again."""
        job = next(e for e in profile.experiences if e.id == topic.detail["experience_id"])
        chosen = [d for d in (topic.detail["old"], topic.detail["new"]) if d.lower() in answer.lower()]
        if len(chosen) != 1:
            return "vague"
        setattr(job, topic.detail["field"], chosen[0])
        return "clear"

    @staticmethod
    def _fill_dates(topic: Topic, found: AnswerFindings, answer: str, profile: CandidateProfile) -> str:
        """Fill in missing dates for one job from the answer."""
        if found.quality in ("refused", "no_experience", "off_topic"):
            return "refused"
        job = next(e for e in profile.experiences if e.id == topic.detail["experience_id"])
        dates = found.experiences[0] if found.experiences else None
        if dates:
            job.start = job.start or clean_date(dates.start, answer)
            job.end = job.end or clean_date(dates.end, answer)
        return "clear" if job.start and job.end else "vague"
