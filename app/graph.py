"""The workflow: shared state, nodes, routing between the two paths, and the two limited loops."""

import asyncio
import operator
from typing import Annotated, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import interrupt

from app.agents.coach import InterviewCoach, OutreachWriter
from app.agents.cover_letter import CoverLetterWriter
from app.agents.cv_parser import CVParser
from app.agents.fact_checker import FactChecker
from app.agents.interview_policy import Interview, after_answer, choose_next, close_named_gaps, plan_build, plan_optimize
from app.agents.interviewer import Interviewer
from app.agents.job_analyst import JobAnalyst
from app.agents.writer import Writer
from app.config import Settings
from app.llm.client import LLMClient
from app.observability.tracing import step
from app.rendering.document import build_document
from app.rendering.pdf import fit_to_pages
from app.schemas import ActivityEvent, ATSReport, CandidateProfile, Contact, CVDraft, GapAnalysis, JobProfile, Verdict
from app.scoring.ats import judge_match, score_cv
from app.scoring.changelog import build_change_log

EXTRAS = ("cover_letter_writer", "interview_coach", "outreach_writer")  # nodes that run only when asked


class CVState(TypedDict, total=False):
    """Everything saved between steps. Values are plain dicts, so any database can store them."""

    path: str
    job_text: str
    cv_text: str
    cv_layout: dict  # pages, has_columns, has_tables
    contact: dict  # taken out of the CV by code and never sent to a model
    warnings: list[str]
    job: dict
    profile: dict
    gaps: dict
    interview: dict
    answer: dict
    confirmed: bool
    draft: dict
    verdicts: list[dict]  # the latest round only; every round is in events
    rewrites: int
    approved: list[str]
    document: dict
    ats_before: dict
    ats_after: dict
    match: dict
    change_log: list[dict]
    cover_letter: list[dict]
    interview_prep: list[dict]
    outreach: dict
    task: str  # which extra to make when the CV is finished
    # operator.add appends new events to the list. Without it, the two parallel agents would clash.
    events: Annotated[list[dict], operator.add]


def _event(agent: str, action: str, detail: str = "", latency_ms: int = 0, verdicts: list[Verdict] | None = None) -> list[dict]:
    """Build one row for the Agent Activity panel."""
    return [ActivityEvent(agent=agent, action=action, detail=detail, latency_ms=latency_ms, verdicts=verdicts or []).model_dump()]


def _count(number: int, noun: str) -> str:
    """ "1 fact", "2 facts"."""
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def build_graph(llm: LLMClient, settings: Settings, checkpointer: BaseCheckpointSaver, *, use_fact_checker: bool = True) -> CompiledStateGraph:
    """Connect the agents. use_fact_checker=False exists only for the evaluation's comparison."""
    analyst, parser, interviewer = JobAnalyst(llm), CVParser(llm), Interviewer(llm)
    writer, checker, letter_writer = Writer(llm), FactChecker(llm), CoverLetterWriter(llm)
    coach, outreach_writer = InterviewCoach(llm), OutreachWriter(llm)

    # ------------------------------------------------------------ routing

    def route_by_input(state: CVState) -> list[str]:
        """The input decides the path. With a CV, both agents start at the same time."""
        if state.get("document"):  # the CV is finished, so this run is a request for an extra
            return [state.get("task") or "cover_letter_writer"]
        return ["job_analyst", "cv_parser"] if state.get("cv_text") else ["job_analyst"]

    def more_questions(state: CVState) -> str:
        """Interview loop. Stops when nothing is open or the question limit is reached."""
        return "ask_question" if choose_next(Interview(**state["interview"])) else "review_profile"

    def after_check(state: CVState) -> str:
        """Rewrite loop. Stops when every claim is supported or the rewrite limit is reached."""
        has_rejected = any(not v["supported"] for v in state["verdicts"])
        return "writer" if has_rejected and state["rewrites"] < settings.max_rewrites else "finalize"

    def after_review(state: CVState) -> str:
        """Saving edits returns to the review screen. Each round needs a click, so it cannot run by itself."""
        return "writer" if state["confirmed"] else "review_profile"

    # ------------------------------------------------------------ gathering facts

    async def job_analyst(state: CVState) -> dict:
        """Read the job post. In Path B this runs at the same time as the CV Parser."""
        async with step(analyst.name) as timing:
            job = await analyst.analyze(state["job_text"])
        detail = f"{job.title or 'Job'}: {_count(len(job.must_have), 'must-have')}, {len(job.nice_to_have)} nice to have."
        return {"job": job.model_dump(), "events": _event(analyst.name, "Read the job description", detail, timing.latency_ms)}

    async def cv_parser(state: CVState) -> dict:
        """Turn the uploaded CV into facts and warn about anything that could not be proven."""
        async with step(parser.name) as timing:
            profile, result = await parser.parse(state["cv_text"])
        profile.contact = Contact(**state["contact"])
        warnings = list(state.get("warnings", []))
        if result.dropped:  # tell the user, so nothing disappears without a trace
            warnings.append("We could not confirm these items in your CV, so check them on the review screen: " + "; ".join(result.dropped[:5]))
        detail = f"Stored {_count(result.added, 'fact')}. Dropped {len(result.dropped)} that the CV text did not prove."
        return {"profile": profile.model_dump(), "warnings": warnings, "events": _event(parser.name, "Read the CV", detail, timing.latency_ms)}

    async def plan_interview(state: CVState) -> dict:
        """Path B compares the CV with the job first. Path A starts from an empty profile."""
        job, profile = JobProfile(**state["job"]), CandidateProfile(**state.get("profile", {}))
        if state["path"] == "build":
            interview = plan_build(job, settings)
            detail = f"{len(interview.topics)} topics, at most {interview.limit} questions."
            return {"profile": profile.model_dump(), "interview": interview.model_dump(), "events": _event(interviewer.name, "Planned the interview", detail)}
        async with step(interviewer.name) as timing:
            gaps = await interviewer.analyze_gaps(job, profile)
        interview = plan_optimize(gaps, profile, settings)
        layout, contact = state["cv_layout"], profile.contact
        simple = not (layout["has_columns"] or layout["has_tables"])
        before = score_cv(state["cv_text"], job, pages=layout["pages"], has_contact=bool(contact.email or contact.phone), simple_layout=simple)
        counts = {s: sum(g.status == s for g in gaps.items) for s in ("matched", "transferable", "missing")}
        detail = ", ".join(f"{n} {s}" for s, n in counts.items()) + f". ATS score before: {before.score}."
        events = _event(interviewer.name, "Compared the CV with the job", detail, timing.latency_ms)
        return {"gaps": gaps.model_dump(), "interview": interview.model_dump(), "ats_before": before.model_dump(), "events": events}

    async def ask_question(state: CVState) -> dict:
        """Word the next question and save it. Asking happens in the next node."""
        interview = Interview(**state["interview"])
        topic, mode = choose_next(interview)
        last = interview.transcript[-1]["answer"] if interview.transcript else ""
        async with step(interviewer.name) as timing:
            text = await interviewer.word_question(topic, mode, JobProfile(**state["job"]), CandidateProfile(**state["profile"]), last)
        interview.current_id, interview.current_mode, interview.question = topic.id, mode, text
        interview.asked += 1
        action = {"new": "Asked a question", "follow_up": "Asked a follow-up", "transferable": "Asked about related experience"}[mode]
        return {"interview": interview.model_dump(), "events": _event(interviewer.name, action, topic.label, timing.latency_ms)}

    async def wait_for_answer(state: CVState) -> dict:
        """Pause here until the user answers. LangGraph saves the state and returns to the API."""
        # On resume this node runs again from its first line, so it must do nothing but wait.
        return {"answer": interrupt({"waiting_for": "answer"})}

    async def record_answer(state: CVState) -> dict:
        """Store the facts in the answer and update the interview plan."""
        interview, profile = Interview(**state["interview"]), CandidateProfile(**state["profile"])
        action, text = state["answer"]["action"], state["answer"].get("answer", "")
        quality, added, dropped, conflicts, latency = "no_experience", 0, 0, [], 0
        if action == "finish":
            interview.finished = True
        elif action == "answer":
            async with step(interviewer.name) as timing:
                quality, result = await interviewer.read_answer(interview.current, interview.question, text, interview.asked, profile)
            added, dropped, conflicts, latency = result.added, len(result.dropped), result.conflicts, timing.latency_ms
        if action != "finish":
            if action == "answer" and quality == "no_experience" and not added:
                close_named_gaps(interview, profile, text)
            after_answer(interview, profile, quality, added, conflicts, settings)
            shown = text if action == "answer" else "I don't have this"
            interview.transcript.append({"question": interview.question, "answer": shown})
        detail = "The user ended the interview." if action == "finish" else f"Answer was {quality.replace('_', ' ')}. Stored {_count(added, 'fact')}, dropped {dropped}."
        return {"interview": interview.model_dump(), "profile": profile.model_dump(), "events": _event(interviewer.name, "Recorded the answer", detail, latency)}

    async def review_profile(state: CVState) -> dict:
        """Pause again, until the user saves edits or clicks Generate."""
        choice = interrupt({"waiting_for": "review"})
        if choice["action"] == "save":
            return {"profile": choice["profile"], "confirmed": False, "events": _event("User", "Edited the profile")}
        return {"confirmed": True, "rewrites": 0, "approved": [], "verdicts": [], "events": _event("User", "Confirmed the profile")}

    # ------------------------------------------------------------ writing and checking

    async def write_cv(state: CVState) -> dict:
        """Write the first draft, or fix the lines that were rejected."""
        rejected = [Verdict(**v) for v in state["verdicts"] if not v["supported"]]
        previous = CVDraft(**state["draft"]) if rejected else None
        async with step(writer.name) as timing:
            draft = await writer.write(JobProfile(**state["job"]), CandidateProfile(**state["profile"]), previous, rejected)
        rewrites = state["rewrites"] + (1 if rejected else 0)
        action = f"Rewrote the CV (rewrite {rewrites} of {settings.max_rewrites})" if rejected else "Wrote the first draft"
        detail = f"Fixing {_count(len(rejected), 'rejected claim')}." if rejected else ""
        return {"draft": draft.model_dump(), "rewrites": rewrites, "events": _event(writer.name, action, detail, timing.latency_ms)}

    async def fact_checker(state: CVState) -> dict:
        """Check every claim and remember the approved ones, so a rewrite does not check them twice."""
        if not use_fact_checker:  # evaluation only: shows what happens without this agent
            return {"verdicts": [], "events": _event(checker.name, "Switched off for this test")}
        async with step(checker.name) as timing:
            verdicts = await checker.check(
                CVDraft(**state["draft"]), CandidateProfile(**state["profile"]), JobProfile(**state["job"]), state["rewrites"] + 1, set(state["approved"])
            )
        bad = sum(not v.supported for v in verdicts)
        detail = f"{len(verdicts) - bad} supported, {bad} rejected."
        approved = sorted({*state["approved"], *(v.text for v in verdicts if v.supported)})
        events = _event(checker.name, "Rejected claims" if bad else "Approved every claim", detail, timing.latency_ms, verdicts)
        return {"verdicts": [v.model_dump() for v in verdicts], "approved": approved, "events": events}

    async def finalize(state: CVState) -> dict:
        """Delete claims that are still unsupported, then build, score and explain the CV."""
        profile, job, draft = CandidateProfile(**state["profile"]), JobProfile(**state["job"]), CVDraft(**state["draft"])
        rejected = {v["text"] for v in state["verdicts"] if not v["supported"]}
        document = build_document(draft, profile, rejected)
        pages = await asyncio.to_thread(fit_to_pages, document, settings.max_cv_output_pages)  # slow work, so other users need not wait
        contact = document.contact
        after = score_cv(document.plain_text(), job, pages=pages, has_contact=bool(contact.email or contact.phone), simple_layout=True)
        changes = build_change_log(profile, draft, document) if state["path"] == "optimize" else []
        events = _event("System", "Deleted unsupported claims", _count(len(rejected), "claim")) if rejected else []
        events += _event("System", "Scored the CV", f"ATS score {after.score}, {_count(pages, 'page')}.")
        return {
            "document": document.model_dump(),
            "ats_after": after.model_dump(),
            "match": judge_match(job, after).model_dump(),
            "change_log": [c.model_dump() for c in changes],
            "events": events,
        }

    async def cover_letter(state: CVState) -> dict:
        """Bonus: a letter from the same facts, checked by the same Fact-Checker."""
        async with step(letter_writer.name) as timing:
            lines, verdicts = await letter_writer.write(JobProfile(**state["job"]), CandidateProfile(**state["profile"]), checker, settings.max_rewrites)
        detail = f"{_count(sum(not v.supported for v in verdicts), 'claim')} rejected."
        return {"cover_letter": [line.model_dump() for line in lines], "events": _event(letter_writer.name, "Wrote a cover letter", detail, timing.latency_ms, verdicts)}

    async def interview_coach(state: CVState) -> dict:
        """Likely interview questions, with talking points from the user's facts."""
        missing = state["match"]["missing_must_haves"]
        async with step(coach.name) as timing:
            questions, verdicts = await coach.prepare(JobProfile(**state["job"]), CandidateProfile(**state["profile"]), missing, checker)
        detail = f"{_count(len(questions), 'question')}. {_count(sum(not v.supported for v in verdicts), 'talking point')} rejected."
        return {"interview_prep": [q.model_dump() for q in questions], "events": _event(coach.name, "Prepared interview questions", detail, timing.latency_ms, verdicts)}

    async def outreach(state: CVState) -> dict:
        """Texts for LinkedIn and for a recruiter."""
        async with step(outreach_writer.name) as timing:
            texts, verdicts = await outreach_writer.write(JobProfile(**state["job"]), CandidateProfile(**state["profile"]), checker)
        detail = f"{_count(sum(not v.supported for v in verdicts), 'claim')} rejected."
        return {"outreach": texts.model_dump(), "events": _event(outreach_writer.name, "Wrote LinkedIn and recruiter texts", detail, timing.latency_ms, verdicts)}

    # ------------------------------------------------------------ connections

    graph = StateGraph(CVState)
    graph.add_node("job_analyst", job_analyst)
    graph.add_node("cv_parser", cv_parser)
    graph.add_node("plan_interview", plan_interview)
    graph.add_node("ask_question", ask_question)
    graph.add_node("wait_for_answer", wait_for_answer)
    graph.add_node("record_answer", record_answer)
    graph.add_node("review_profile", review_profile)
    graph.add_node("writer", write_cv)
    graph.add_node("fact_checker", fact_checker)
    graph.add_node("finalize", finalize)
    graph.add_node("cover_letter_writer", cover_letter)
    graph.add_node("interview_coach", interview_coach)
    graph.add_node("outreach_writer", outreach)

    graph.add_conditional_edges(START, route_by_input, ["job_analyst", "cv_parser", *EXTRAS])
    graph.add_edge("job_analyst", "plan_interview")  # when both agents run, this waits for both
    graph.add_edge("cv_parser", "plan_interview")
    graph.add_conditional_edges("plan_interview", more_questions, ["ask_question", "review_profile"])
    graph.add_edge("ask_question", "wait_for_answer")
    graph.add_edge("wait_for_answer", "record_answer")
    graph.add_conditional_edges("record_answer", more_questions, ["ask_question", "review_profile"])
    graph.add_conditional_edges("review_profile", after_review, ["review_profile", "writer"])
    graph.add_edge("writer", "fact_checker")
    graph.add_conditional_edges("fact_checker", after_check, ["writer", "finalize"])
    graph.add_edge("finalize", END)
    for extra in EXTRAS:
        graph.add_edge(extra, END)
    return graph.compile(checkpointer=checkpointer)


def initial_state(job_text: str, cv_text: str = "", layout: dict | None = None, contact: Contact | None = None, warnings: list[str] | None = None) -> CVState:
    """The state a new session starts with."""
    return {
        "path": "optimize" if cv_text else "build",
        "job_text": job_text,
        "cv_text": cv_text,
        "cv_layout": layout or {},
        "contact": (contact or Contact()).model_dump(),
        "warnings": warnings or [],
        "events": _event("Router", "Chose the path", "A CV was uploaded: optimize it." if cv_text else "No CV: build one from an interview."),
    }


def report_from(value: dict | None) -> ATSReport | None:
    """Read a saved ATS report, if there is one."""
    return ATSReport(**value) if value else None


def gaps_from(value: dict | None) -> GapAnalysis | None:
    """Read a saved gap analysis, if there is one."""
    return GapAnalysis(**value) if value else None
