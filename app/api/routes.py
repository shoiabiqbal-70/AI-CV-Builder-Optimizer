"""API routes. Each one reads the request, calls the service and returns the result."""

from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, Request, Response, UploadFile

from app.api.dependencies import Service, Session
from app.errors import FileTooLarge
from app.schemas import ActivityEvent, AnswerRequest, CVResult, ErrorResponse, FileInfo, ProfileUpdate, SessionCreated, SessionState

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def errors(*codes: int) -> dict:
    """Describe error responses in the API documentation."""
    names = {
        400: "Unusable input",
        404: "Session or file not found",
        409: "Not allowed at this stage",
        413: "File too large",
        415: "Unsupported file type",
        422: "Invalid request data",
        429: "Too many requests",
        503: "AI model unavailable",
    }
    return {code: {"model": ErrorResponse, "description": names[code]} for code in codes}


router = APIRouter(prefix="/api/v1", responses=errors(429))


async def read_upload(upload: UploadFile | None, limit: int) -> bytes | None:
    """Read an upload in pieces and stop at the limit, so a huge file cannot fill the memory."""
    if upload is None or not upload.filename:
        return None
    content = bytearray()
    while piece := await upload.read(64 * 1024):
        content += piece
        if len(content) > limit:
            raise FileTooLarge(f"The file is over {limit // (1024 * 1024)} MB.")
    return bytes(content)


@router.post("/sessions", status_code=201, response_model=SessionCreated, tags=["Session"], summary="Start a session", responses=errors(400, 413, 415, 422, 503))
async def create_session(
    request: Request,
    service: Service,
    job_description: Annotated[str, Form(description="The job description as text.", examples=["Backend Developer. Requirements: Python, FastAPI, PostgreSQL..."])] = "",
    job_file: Annotated[UploadFile | None, File(description="Or the job description as a PDF, DOCX, TXT or MD file.")] = None,
    cv_file: Annotated[UploadFile | None, File(description="Your current CV as a PDF or DOCX file. Leave it out to build a CV from scratch.")] = None,
) -> SessionCreated:
    """Send a job description to build a CV from scratch, or add a CV to optimize it.

    The router picks the path from the input. Keep the returned token: every other request needs it
    in the X-Session-Token header.
    """
    request.app.state.session_limiter.check(request.client.host if request.client else "unknown")
    limit = service.settings.max_upload_bytes
    return await service.create(job_description, await read_upload(job_file, limit), await read_upload(cv_file, limit))


@router.get("/sessions/{session_id}", response_model=SessionState, tags=["Session"], summary="Read the session", responses=errors(404))
async def get_session(session: Session, service: Service) -> SessionState:
    """Return the current stage, question, gap analysis and profile. Use it to resume after a page reload."""
    return await service.state(session.id)


@router.post("/sessions/{session_id}/answers", response_model=SessionState, tags=["Interview"], summary="Answer the question", responses=errors(400, 404, 409, 422, 503))
async def answer_question(body: AnswerRequest, session: Session, service: Service) -> SessionState:
    """Send an answer, say you have no such experience, or finish the interview early."""
    return await service.answer(session.id, session.path, body)


@router.put(
    "/sessions/{session_id}/profile", response_model=SessionState, tags=["Interview"], summary="Save the reviewed profile", responses=errors(400, 404, 409, 422, 503)
)
async def save_profile(body: ProfileUpdate, session: Session, service: Service) -> SessionState:
    """Save edits to the collected facts and add contact details."""
    return await service.save_profile(session.id, session.path, body.profile)


@router.post("/sessions/{session_id}/generate", status_code=201, response_model=CVResult, tags=["CV"], summary="Generate the CV", responses=errors(404, 409, 503))
async def generate(session: Session, service: Service) -> CVResult:
    """Write the CV, check every claim, score it and return it."""
    return await service.generate(session.id, session.path)


@router.get("/sessions/{session_id}/report", response_model=CVResult, tags=["CV"], summary="Read the CV and its reports", responses=errors(404, 409))
async def report(session: Session, service: Service) -> CVResult:
    """Return the CV, ATS score, match level and change log."""
    return await service.result(session.id)


@router.get("/sessions/{session_id}/activity", response_model=list[ActivityEvent], tags=["CV"], summary="See what the agents did", responses=errors(404))
async def activity(session: Session, service: Service) -> list[ActivityEvent]:
    """Return every agent step in order, with every Fact-Checker verdict."""
    return await service.activity(session.id)


@router.post(
    "/sessions/{session_id}/cover-letter", status_code=201, response_model=CVResult, tags=["CV"], summary="Write a cover letter", responses=errors(404, 409, 503)
)
async def cover_letter(session: Session, service: Service) -> CVResult:
    """Write a cover letter from the same facts, with the same fact check."""
    return await service.cover_letter(session.id, session.path)


@router.get("/sessions/{session_id}/files", response_model=list[FileInfo], tags=["Files"], summary="List the files", responses=errors(404, 409))
async def list_files(session: Session, service: Service) -> list[FileInfo]:
    """List the files you can download."""
    return await service.files(session.id)


@router.get("/sessions/{session_id}/files/{file_format}", tags=["Files"], summary="Download the CV", responses=errors(404, 409, 422))
async def download(file_format: Literal["pdf", "docx"], session: Session, service: Service, template: Literal["classic", "modern"] = "classic") -> Response:
    """Download the CV as PDF or DOCX, in the classic or modern template."""
    content = await service.file(session.id, file_format, template)
    return Response(content, media_type=MEDIA_TYPES[file_format], headers={"Content-Disposition": f'attachment; filename="CV.{file_format}"'})


@router.delete("/sessions/{session_id}", status_code=204, tags=["Session"], summary="Delete the session", responses=errors(404))
async def delete_session(session: Session, service: Service) -> Response:
    """Delete the session, its CV and everything the user entered."""
    await service.delete(session.id)
    return Response(status_code=204)


@router.get("/metrics", tags=["Service"], summary="Monitoring numbers")
async def metrics(service: Service) -> dict:
    """Latency (p50 and p95), tokens, cost and error rate, per agent and per path. Holds no personal data."""
    return await service.metrics()


@router.get("/health", tags=["Service"], summary="Health check")
async def health() -> dict:
    """Show that the service is running."""
    return {"status": "ok"}
