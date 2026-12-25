"""Business logic between the API routes and the graph."""

import asyncio
import hashlib
import hmac
import secrets
from collections import defaultdict

from langgraph.types import Command

from app.agents.interview_policy import Interview
from app.config import Settings
from app.errors import BadInput, NotFound, WrongStage
from app.graph import build_graph, gaps_from, initial_state, report_from
from app.guardrails import check_answer, check_job_text, mask_contacts, output_problem, remove_injection_lines
from app.llm.client import LLMClient
from app.observability.metrics import summarize
from app.observability.tracing import LangfuseExporter, Trace, start_trace
from app.parsing.files import extract_text
from app.rendering.docx import render_docx
from app.rendering.pdf import render_pdf
from app.schemas import (
    ActivityEvent,
    AnswerRequest,
    ATSReport,
    CandidateProfile,
    Change,
    CurrentQuestion,
    CVDocument,
    CVLine,
    CVResult,
    FileInfo,
    JobProfile,
    MatchReport,
    SessionCreated,
    SessionState,
    Source,
)
from app.storage.store import Store

_WORKING_ON_CV = {"writer", "fact_checker", "finalize"}


def _hash(token: str) -> str:
    """Store only a hash, so a leaked database does not open anyone's session."""
    return hashlib.sha256(token.encode()).hexdigest()


class SessionService:
    """Creates sessions, moves them forward and reads their results."""

    def __init__(self, settings: Settings, llm: LLMClient, store: Store, checkpointer):
        self.settings, self.llm, self.store, self.checkpointer = settings, llm, store, checkpointer
        self.graph = build_graph(llm, settings, checkpointer)
        self.exporter = LangfuseExporter(settings)
        self.locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)  # one change at a time per session

    # ------------------------------------------------------------ helpers

    @staticmethod
    def _config(session_id: str) -> dict:
        """LangGraph finds a session's saved state by its thread id."""
        return {"configurable": {"thread_id": session_id}, "recursion_limit": 60}

    async def _save_trace(self, trace: Trace) -> None:
        """Keep our own numbers first, then send them to Langfuse if it is set up."""
        await self.store.add_steps(trace)
        await self.exporter.send(trace)

    async def _advance(self, session_id: str, path: str, graph_input) -> None:
        """Run the graph until it pauses or ends."""
        async with start_trace(session_id, path, self._save_trace):
            await self.graph.ainvoke(graph_input, self._config(session_id))

    async def _snapshot(self, session_id: str):
        """Read the saved state. `next` names the node the graph is waiting to run."""
        return await self.graph.aget_state(self._config(session_id))

    async def authorize(self, session_id: str, token: str) -> str:
        """Check the token and return the session's path. Wrong token and unknown id look the same."""
        record = await self.store.get_session(session_id)
        if not record or not hmac.compare_digest(record[0], _hash(token)):
            raise NotFound("This session does not exist or has expired.")
        return record[1]

    def _lock(self, session_id: str) -> asyncio.Lock:
        """Refuse a second change while the first one is still running, e.g. after a double click."""
        if self.locks[session_id].locked():
            raise WrongStage("Still working on your last request. Please wait a moment.", code="busy")
        return self.locks[session_id]

    @staticmethod
    def _stage(snapshot) -> str:
        """Turn the next node into the screen the user should see."""
        waiting = snapshot.next[0] if snapshot.next else ""
        if waiting in _WORKING_ON_CV:
            return "writing"
        screens = {"": "completed", "cover_letter_writer": "completed", "wait_for_answer": "interview", "review_profile": "review"}
        return screens.get(waiting, "reading_answer")

    # ------------------------------------------------------------ starting

    async def create(self, job_text: str, job_file: bytes | None, cv_file: bytes | None) -> SessionCreated:
        """Check the input, start the graph and run it to its first pause."""
        await self.delete_expired()
        warnings = []
        if job_file is not None:
            job_text = extract_text(job_file, self.settings, allow_text=True).text
        job_text = check_job_text(job_text, self.settings)
        if remove_injection_lines(job_text)[1]:
            warnings.append("The job description contained text that tried to give the AI orders. We ignored it.")

        if cv_file is not None:  # Path B
            cv = extract_text(cv_file, self.settings)
            cv_text, removed = remove_injection_lines(cv.text)
            if removed or cv.hidden_text_removed:
                warnings.append("The CV contained hidden text or text that tried to give the AI orders. We ignored it.")
            cv_text, contact = mask_contacts(cv_text)
            layout = cv.model_dump(include={"pages", "has_columns", "has_tables"})
            state = initial_state(job_text, cv_text, layout, contact, warnings)
        else:  # Path A
            state = initial_state(job_text, warnings=warnings)

        session_id, token = secrets.token_urlsafe(12), secrets.token_urlsafe(32)
        await self.store.add_session(session_id, _hash(token), state["path"], self.settings.session_ttl_hours)
        try:
            await self._advance(session_id, state["path"], state)
        except Exception:
            await self.delete(session_id)  # nothing useful was saved, so leave no private data behind
            raise
        return SessionCreated(token=token, **(await self.state(session_id)).model_dump())

    async def state(self, session_id: str) -> SessionState:
        """Everything the frontend needs to draw the current screen."""
        snapshot = await self._snapshot(session_id)
        values, stage = snapshot.values, self._stage(snapshot)
        interview = Interview(**values["interview"]) if values.get("interview") else None
        question = None
        if stage == "interview" and interview:
            question = CurrentQuestion(text=interview.question, number=interview.asked, limit=interview.limit, notice=interview.notice)
        return SessionState(
            session_id=session_id,
            path=values["path"],
            stage=stage,
            job=JobProfile(**values["job"]) if values.get("job") else None,
            question=question,
            transcript=interview.transcript if interview else [],
            gaps=gaps_from(values.get("gaps")),
            ats_before=report_from(values.get("ats_before")),
            profile=CandidateProfile(**values["profile"]) if values.get("profile") else None,
            warnings=values.get("warnings", []),
        )

    # ------------------------------------------------------------ interview and review

    async def answer(self, session_id: str, path: str, request: AnswerRequest) -> SessionState:
        """Send one answer into the paused graph."""
        async with self._lock(session_id):
            snapshot = await self._snapshot(session_id)
            waiting = snapshot.next[0] if snapshot.next else ""
            if waiting == "wait_for_answer":
                if request.action == "answer":
                    request.answer = check_answer(request.answer, self.settings)
                await self._advance(session_id, path, Command(resume=request.model_dump()))
            elif waiting in {"record_answer", "ask_question"}:
                # The model failed after the answer was saved. None means "carry on from the saved step".
                await self._advance(session_id, path, None)
            else:
                raise WrongStage("The interview is already finished.")
        return await self.state(session_id)

    async def save_profile(self, session_id: str, path: str, new: CandidateProfile) -> SessionState:
        """Save the user's edits. Anything they changed is marked as their own edit."""
        async with self._lock(session_id):
            snapshot = await self._snapshot(session_id)
            if self._stage(snapshot) != "review":
                raise WrongStage("The profile can be edited only on the review screen.")
            old = CandidateProfile(**snapshot.values["profile"])
            known = {i.id: i for i in [*old.experiences, *old.education, *old.certifications, *old.facts]}
            for item in [*new.experiences, *new.education, *new.certifications, *new.facts]:
                before = known.get(item.id)
                if before is None:
                    item.id = ""  # a new row gets a fresh id
                    item.source = Source(type="user_edit", location="Profile review")
                elif item.model_dump(exclude={"source"}) == before.model_dump(exclude={"source"}):
                    item.source = before.source  # the browser cannot change where a fact came from
                else:
                    # Drop the old quote, or the Fact-Checker could still approve the value the user corrected.
                    item.source = Source(type="user_edit", location="Profile review")
            jobs = {e.id for e in new.experiences}
            for fact in new.facts:
                if fact.experience_id not in jobs:
                    fact.experience_id = ""  # its job was deleted
                if problem := output_problem(fact.text):
                    raise BadInput(f'"{fact.text[:60]}" cannot go in the CV. {problem} Use the personal details box if you really want it.', code="protected_attribute")
            new.assign_ids()
            await self._advance(session_id, path, Command(resume={"action": "save", "profile": new.model_dump()}))
        return await self.state(session_id)

    # ------------------------------------------------------------ generating and results

    async def generate(self, session_id: str, path: str) -> CVResult:
        """Write, check, score and build the CV."""
        async with self._lock(session_id):
            snapshot = await self._snapshot(session_id)
            waiting = snapshot.next[0] if snapshot.next else ""
            if waiting == "review_profile":
                profile = CandidateProfile(**snapshot.values["profile"])
                if not (profile.experiences or profile.facts or profile.education):
                    raise WrongStage("There are no facts to write a CV from. Add some on the review screen.", code="empty_profile")
                await self._advance(session_id, path, Command(resume={"action": "generate"}))
            elif waiting in _WORKING_ON_CV:
                await self._advance(session_id, path, None)  # continue after a model failure
            elif not waiting:
                raise WrongStage("This CV has already been generated.", code="already_generated")
            else:
                raise WrongStage("Finish the interview before generating the CV.", code="interview_not_finished")
        return await self.result(session_id)

    async def _finished_values(self, session_id: str) -> dict:
        """Return the saved state, or raise 409 if there is no CV yet."""
        snapshot = await self._snapshot(session_id)
        if not snapshot.values.get("document"):
            raise WrongStage("Generate the CV first.", code="not_generated")
        return snapshot.values

    async def result(self, session_id: str) -> CVResult:
        """The finished CV and its reports."""
        values = await self._finished_values(session_id)
        return CVResult(
            document=CVDocument(**values["document"]),
            ats_before=report_from(values.get("ats_before")),
            ats_after=ATSReport(**values["ats_after"]),
            match=MatchReport(**values["match"]),
            change_log=[Change(**c) for c in values.get("change_log", [])],
            cover_letter=[CVLine(**x) for x in values.get("cover_letter", [])],
        )

    async def activity(self, session_id: str) -> list[ActivityEvent]:
        """Every agent step and every verdict, in order."""
        snapshot = await self._snapshot(session_id)
        return [ActivityEvent(**e) for e in snapshot.values.get("events", [])]

    async def files(self, session_id: str) -> list[FileInfo]:
        """List the files that can be downloaded."""
        await self._finished_values(session_id)
        return [FileInfo(format=f, filename=f"CV.{f}", url=f"/api/v1/sessions/{session_id}/files/{f}") for f in ("pdf", "docx")]

    async def file(self, session_id: str, file_format: str, template: str) -> bytes:
        """Build a file when it is asked for. Files are never stored, so there are none to leak or delete."""
        document = CVDocument(**(await self._finished_values(session_id))["document"])
        render = {"pdf": render_pdf, "docx": render_docx}[file_format]
        return await asyncio.to_thread(render, document, template)  # rendering is slow work, so use a thread

    async def cover_letter(self, session_id: str, path: str) -> CVResult:
        """Bonus: write a cover letter from the same facts, checked by the same Fact-Checker."""
        async with self._lock(session_id):
            await self._finished_values(session_id)  # raises 409 if there is no CV yet
            snapshot = await self._snapshot(session_id)
            # A finished graph starts again from its router, which sees the CV and goes to the letter.
            # If an earlier try failed half-way, None carries on from the failed step.
            await self._advance(session_id, path, None if snapshot.next else {"cover_letter": []})
        return await self.result(session_id)

    # ------------------------------------------------------------ deleting and metrics

    async def delete(self, session_id: str) -> None:
        """Remove the session and everything the user gave us."""
        await self.checkpointer.adelete_thread(session_id)
        await self.store.delete_session(session_id)
        self.locks.pop(session_id, None)

    async def delete_expired(self) -> None:
        """Clean up old sessions. Runs whenever a new session starts, so no separate job is needed."""
        for session_id in await self.store.expired_sessions():
            await self.delete(session_id)

    async def metrics(self) -> dict:
        """Latency, tokens, cost and error rate, per agent and per path."""
        return summarize(await self.store.steps())
