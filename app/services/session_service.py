"""Business logic between the API routes and the graph."""

import asyncio
import hashlib
import hmac
import logging
import secrets
from collections import defaultdict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.types import Command, StateSnapshot

from app.agents.fact_checker import FactChecker
from app.agents.interview_policy import Interview
from app.config import Settings
from app.errors import BadInput, NotFound, WrongStage
from app.graph import EXTRAS, build_graph, gaps_from, initial_state, report_from
from app.guardrails import check_answer, check_job_text, mask_contacts, output_problem, remove_injection_lines
from app.llm.client import LLMClient
from app.observability.metrics import summarize
from app.observability.tracing import LangfuseExporter, Trace, start_trace
from app.parsing.files import extract_text
from app.parsing.photo import passport_photo
from app.rendering.docx import render_docx
from app.rendering.export import to_json_resume, to_text
from app.rendering.letter import letter_docx, letter_pdf
from app.rendering.pdf import count_pages, render_pdf
from app.rendering.preview import pdf_to_png
from app.schemas import (
    SECTION_TITLES,
    ActivityEvent,
    AnswerRequest,
    ATSReport,
    CandidateProfile,
    Change,
    CurrentQuestion,
    CVDocument,
    CVLine,
    CVResult,
    DraftLine,
    FileInfo,
    JobProfile,
    LineEdit,
    MatchReport,
    Outreach,
    PrepQuestion,
    SessionCreated,
    SessionState,
    Source,
)
from app.scoring.ats import judge_match, score_cv
from app.storage.store import Store

log = logging.getLogger("cv_builder")
_WORKING_ON_CV = {"writer", "fact_checker", "finalize"}


def _hash(token: str) -> str:
    """Store only a hash, so a leaked database does not open anyone's session."""
    return hashlib.sha256(token.encode()).hexdigest()


class SessionService:
    """Creates sessions, moves them forward and reads their results."""

    def __init__(self, settings: Settings, llm: LLMClient, store: Store, checkpointer: BaseCheckpointSaver) -> None:
        """Connect the graph, the storage and the tracing."""
        self.settings, self.llm, self.store, self.checkpointer = settings, llm, store, checkpointer
        self.graph = build_graph(llm, settings, checkpointer)
        self.rules = FactChecker(llm)  # only its exact rules are used here
        self.exporter = LangfuseExporter(settings)
        self.locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)  # one change at a time per session
        self.sending: set[asyncio.Task] = set()  # traces on their way to Langfuse

    # ------------------------------------------------------------ helpers

    @staticmethod
    def _config(session_id: str) -> dict:
        """LangGraph finds a session's saved state by its thread id."""
        return {"configurable": {"thread_id": session_id}, "recursion_limit": 60}

    async def _save_trace(self, trace: Trace) -> None:
        """Keep our own numbers, then send them to Langfuse in the background, so the user never waits for it."""
        await self.store.add_steps(trace)
        task = asyncio.create_task(self._send_trace(trace))
        self.sending.add(task)  # without this reference, Python could drop a task that is still running
        task.add_done_callback(self.sending.discard)

    async def _send_trace(self, trace: Trace) -> None:
        """Send one trace. A failure is only logged, because monitoring must never break the user's request."""
        try:
            await self.exporter.send(trace)
        except Exception as error:
            log.warning("sending a trace failed: %s", type(error).__name__)

    async def close(self) -> None:
        """Let traces that are still on their way arrive before the app stops."""
        await asyncio.gather(*self.sending)

    async def _advance(self, session_id: str, path: str, graph_input: dict | Command) -> None:
        """Run the graph until it pauses or ends."""
        async with start_trace(session_id, path, self._save_trace):
            await self.graph.ainvoke(graph_input, self._config(session_id))

    async def _snapshot(self, session_id: str) -> StateSnapshot:
        """Read the saved state. `next` names the node the graph is waiting to run."""
        return await self.graph.aget_state(self._config(session_id))

    async def authorize(self, session_id: str, token: str, user_id: str = "") -> str:
        """Check who is asking and return the session's path. "Not yours" and "unknown" look the same.

        A session in an account opens only for its owner. A guest's session opens with its own token.
        """
        record = await self.store.get_session(session_id)
        if record:
            token_hash, path, owner = record
            if owner == user_id if owner else hmac.compare_digest(token_hash, _hash(token)):
                return path
        raise NotFound("This session does not exist or has expired.")

    def _lock(self, session_id: str) -> asyncio.Lock:
        """Refuse a second change while the first one is still running, e.g. after a double click."""
        if self.locks[session_id].locked():
            raise WrongStage("Still working on your last request. Please wait a moment.", code="busy")
        return self.locks[session_id]

    @staticmethod
    def _stage(snapshot: StateSnapshot) -> str:
        """Turn the next node into the screen the user should see."""
        waiting = snapshot.next[0] if snapshot.next else ""
        if waiting in _WORKING_ON_CV:
            return "writing"
        screens = {"": "completed", **dict.fromkeys(EXTRAS, "completed"), "wait_for_answer": "interview", "review_profile": "review"}
        return screens.get(waiting, "reading_answer")

    # ------------------------------------------------------------ starting

    async def create(self, job_text: str, job_file: bytes | None, cv_file: bytes | None, user_id: str = "") -> SessionCreated:
        """Check the input, start the graph and run it to its first pause."""
        await self.delete_expired()
        warnings = []
        if job_file is not None:
            job_text = (await asyncio.to_thread(extract_text, job_file, self.settings)).text  # reading a file is slow work, so use a thread
        job_text = check_job_text(job_text, self.settings)
        if remove_injection_lines(job_text)[1]:
            warnings.append("The job description contained text that tried to give the AI orders. We ignored it.")

        if cv_file is not None:  # Path B
            cv = await asyncio.to_thread(extract_text, cv_file, self.settings)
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
            if user_id:
                await self.save_to_account(session_id, user_id)
        except Exception:
            await self.delete(session_id)  # nothing useful was saved, so leave no private data behind
            raise
        return SessionCreated(token=token, **(await self.state(session_id)).model_dump())

    async def state(self, session_id: str) -> SessionState:
        """Everything the frontend needs to draw the current screen."""
        snapshot = await self._snapshot(session_id)
        values, stage = snapshot.values, self._stage(snapshot)
        if not values:  # deleted in another tab while this request was running
            raise NotFound("This session does not exist or has expired.")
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

    async def save_to_account(self, session_id: str, user_id: str) -> None:
        """Keep this session in the user's account. From now on only that user can open it."""
        job = (await self._snapshot(session_id)).values.get("job") or {}
        await self.store.own_session(session_id, user_id, job.get("title") or "Untitled job", self.settings.saved_session_ttl_hours)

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
            new.extras = [x for x in new.extras if any(t.strip() for t in (x.title, x.organisation, x.date, x.detail))]  # drop empty rows
            for extra in new.extras:
                name = SECTION_TITLES[extra.kind]
                if not extra.title.strip():
                    raise BadInput(f"One row under {name} has no name. Fill it in or delete the row.", code="missing_title")
                for text in (extra.title, extra.organisation, extra.detail):
                    if problem := output_problem(text):
                        raise BadInput(f'"{text[:60]}" cannot go under {name}. {problem} Use the personal details box if you really want it.', code="protected_attribute")
            known = {i.id: i for i in [*old.experiences, *old.education, *old.certifications, *old.facts, *old.extras]}
            for item in [*new.experiences, *new.education, *new.certifications, *new.facts, *new.extras]:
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
            interview_prep=[PrepQuestion(**x) for x in values.get("interview_prep", [])],
            outreach=Outreach(**values.get("outreach", {})),
        )

    async def activity(self, session_id: str) -> list[ActivityEvent]:
        """Every agent step and every verdict, in order."""
        snapshot = await self._snapshot(session_id)
        return [ActivityEvent(**e) for e in snapshot.values.get("events", [])]

    async def files(self, session_id: str) -> list[FileInfo]:
        """List the files that can be downloaded."""
        await self._finished_values(session_id)
        return [FileInfo(format=f, filename=f"CV.{f}", url=f"/api/v1/sessions/{session_id}/files/{f}") for f in ("pdf", "docx", "txt", "json")]

    async def file(self, session_id: str, file_format: str, template: str, with_photo: bool = True, accent: str = "") -> bytes:
        """Build a file when it is asked for. Files are never stored, so there are none to leak or delete."""
        values = await self._finished_values(session_id)
        document = CVDocument(**values["document"])
        if file_format == "txt":
            return to_text(document).encode()
        if file_format == "json":
            return to_json_resume(document, CandidateProfile(**values["profile"])).encode()
        photo = await self.store.get_photo(session_id) if with_photo else None
        if file_format == "docx":
            return await asyncio.to_thread(render_docx, document, template, photo, accent)  # rendering is slow work, so use a thread
        pdf = await asyncio.to_thread(render_pdf, document, template, photo, self.settings.max_cv_output_pages, accent)
        return pdf if file_format == "pdf" else await asyncio.to_thread(pdf_to_png, pdf)

    async def letter_file(self, session_id: str, file_format: str, template: str, accent: str = "") -> bytes:
        """The cover letter as PDF or DOCX, in the look of the chosen CV design."""
        values = await self._finished_values(session_id)
        lines = [CVLine(**x).text for x in values.get("cover_letter", [])]
        if not lines:
            raise WrongStage("Write the cover letter first.", code="no_letter")
        render = {"pdf": letter_pdf, "docx": letter_docx}[file_format]
        return await asyncio.to_thread(render, CVDocument(**values["document"]).contact, lines, template, accent)

    # ------------------------------------------------------------ changing a finished CV

    async def edit_line(self, session_id: str, edit: LineEdit) -> CVResult:
        """Change or remove one line. The line is marked, because the Fact-Checker has not seen the new wording."""
        async with self._lock(session_id):
            values = await self._finished_values(session_id)
            after = " ".join(edit.after.split())
            if problem := output_problem(after):
                raise BadInput(f"This line cannot go in the CV. {problem}", code="protected_attribute")
            document, letter = CVDocument(**values["document"]), [CVLine(**x) for x in values.get("cover_letter", [])]
            profile, job = CandidateProfile(**values["profile"]), JobProfile(**values["job"])
            groups = [letter, *(s.lines for s in document.sections), *(e.bullets for s in document.sections for e in s.entries)]
            found = False
            for lines in groups:
                for line in [x for x in lines if x.text == edit.before]:
                    found = True
                    if not after:
                        lines.remove(line)
                        continue
                    warning = self.rules.check_with_code("edit", DraftLine(text=after, fact_ids=line.fact_ids), "", profile, job) if line.fact_ids else ""
                    line.text, line.edited, line.warning = after, True, warning
            if not found:
                raise BadInput("This line is no longer in the CV. Reload the page and try again.", code="line_not_found")
            document.sections = [s for s in document.sections if s.lines or s.entries]
            pages = await asyncio.to_thread(lambda: count_pages(render_pdf(document)))
            contact = document.contact
            score = score_cv(document.plain_text(), job, pages=pages, has_contact=bool(contact.email or contact.phone), simple_layout=True)
            event = ActivityEvent(agent="User", action="Edited a line" if after else "Removed a line")
            update = {
                "document": document.model_dump(),
                "cover_letter": [x.model_dump() for x in letter],
                "ats_after": score.model_dump(),
                "match": judge_match(job, score).model_dump(),
                "events": [event.model_dump()],
            }
            await self.graph.aupdate_state(self._config(session_id), update, as_node="finalize")
        return await self.result(session_id)

    async def reopen(self, session_id: str, path: str) -> SessionState:
        """Go back to the review screen to change facts. The old CV and its extras are dropped."""
        async with self._lock(session_id):
            await self._finished_values(session_id)
            event = ActivityEvent(agent="User", action="Went back to change the facts")
            cleared = {"document": {}, "cover_letter": [], "interview_prep": [], "outreach": {}, "change_log": [], "events": [event.model_dump()]}
            # Continuing "after record_answer" leads to the review screen, because the interview is over.
            interview = {**(await self._snapshot(session_id)).values["interview"], "finished": True}
            await self.graph.aupdate_state(self._config(session_id), {**cleared, "interview": interview}, as_node="record_answer")
            await self._advance(session_id, path, None)
        return await self.state(session_id)

    # ------------------------------------------------------------ photo

    async def save_photo(self, session_id: str, content: bytes) -> None:
        """Crop the picture to passport size and keep it with the session."""
        await self.store.save_photo(session_id, await asyncio.to_thread(passport_photo, content))

    async def photo(self, session_id: str) -> bytes | None:
        """The cropped photo, if the user added one."""
        return await self.store.get_photo(session_id)

    async def delete_photo(self, session_id: str) -> None:
        """Remove the photo."""
        await self.store.delete_photo(session_id)

    async def extra(self, session_id: str, path: str, node: str) -> CVResult:
        """Make a cover letter, interview practice or LinkedIn texts from the same facts, with the same checks."""
        async with self._lock(session_id):
            await self._finished_values(session_id)  # raises 409 if there is no CV yet
            snapshot = await self._snapshot(session_id)
            # A finished graph starts again from its router, which sees the CV and goes to the chosen node.
            # If an earlier try of the same extra failed half-way, None carries on from the failed step.
            await self._advance(session_id, path, None if snapshot.next == (node,) else {"task": node})
        return await self.result(session_id)

    # ------------------------------------------------------------ deleting and metrics

    async def delete(self, session_id: str) -> None:
        """Remove the session and everything the user gave us.

        This waits for a step that is still running. Otherwise that step would save the CV again after the deletion.
        """
        async with self.locks[session_id]:
            await self.checkpointer.adelete_thread(session_id)
            await self.store.delete_session(session_id)
        self.locks.pop(session_id, None)

    async def delete_account(self, user_id: str) -> None:
        """Remove the account with every CV in it."""
        for row in await self.store.sessions_of(user_id):
            await self.delete(row[0])
        await self.store.delete_user(user_id)

    async def delete_expired(self) -> None:
        """Clean up old sessions. Runs whenever a new session starts, so no separate job is needed."""
        for session_id in await self.store.expired_sessions():
            if not self.locks[session_id].locked():  # still in use, so the next clean-up removes it
                await self.delete(session_id)

    async def metrics(self) -> dict:
        """Latency, tokens, cost and error rate, per agent and per path."""
        return summarize(await self.store.steps())
