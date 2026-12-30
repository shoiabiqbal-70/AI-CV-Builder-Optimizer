"""API routes. Each one reads the request, calls the service and returns the result."""

from typing import Annotated, Literal

from fastapi import APIRouter, Body, File, Form, Query, Request, Response, UploadFile

from app.api import examples
from app.api.dependencies import Service, Session, UserOrGuest
from app.errors import BadInput, FileTooLarge
from app.parsing.job_page import read_job_page
from app.rendering.templates import TEMPLATES
from app.schemas import (
    ActivityEvent,
    AnswerRequest,
    CVResult,
    ErrorResponse,
    FileInfo,
    JobLink,
    JobPost,
    LineEdit,
    ProfileUpdate,
    SessionCreated,
    SessionState,
    TemplateInfo,
)

Accent = Annotated[str, Query(pattern="^([0-9a-fA-F]{6})?$", description="Your own color as six hex digits, such as 7a3cff. Empty keeps the design's color.")]
TemplateName = Literal[tuple(TEMPLATES)]  # an unknown design gives 422, like any other wrong value
MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain; charset=utf-8",
    "json": "application/json",
}


def errors(*codes: int) -> dict:
    """Describe error responses in the API documentation, each with an example."""
    names = {
        400: "Unusable input",
        401: "Not signed in",
        404: "Session or file not found",
        409: "Not allowed at this stage",
        413: "File too large",
        415: "Unsupported file type",
        422: "Invalid request data",
        429: "Too many requests",
        503: "AI model unavailable",
    }
    return {
        code: {"model": ErrorResponse, "description": names[code], "content": {"application/json": {"example": {**examples.ERRORS[code], "request_id": "3e08166c9867"}}}}
        for code in codes
    }


def shows(example: dict | list, status: int = 200) -> dict:
    """Add an example of a successful JSON response to the API documentation."""
    return {status: {"content": {"application/json": {"example": example}}}}


def sends(description: str, *media_types: str) -> dict:
    """Describe a file download, which has no JSON to show."""
    return {200: {"description": description, "content": {m: {"schema": {"type": "string", "format": "binary"}} for m in media_types}}}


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


@router.post(
    "/job-post", response_model=JobPost, tags=["Session"], summary="Read a job post from a link", responses=shows(examples.JOB_POST) | errors(400, 422)
)
async def read_job_post(body: Annotated[JobLink, Body(openapi_examples=examples.JOB_LINKS)], request: Request, service: Service) -> JobPost:
    """Open a public web page and return the job post in it. Check the text, then send it to POST /sessions.

    Pages that need a sign-in cannot be read. Links into private networks are refused.
    """
    request.app.state.job_page_limiter.check(request.client.host if request.client else "unknown")
    return await read_job_page(body.link, service.settings, request.app.state.job_page_transport)


@router.post(
    "/sessions",
    status_code=201,
    response_model=SessionCreated,
    tags=["Session"],
    summary="Start a session",
    responses=shows(examples.CREATED, 201) | errors(400, 401, 413, 415, 422, 503),
)
async def create_session(
    request: Request,
    service: Service,
    user_id: UserOrGuest,
    job_description: Annotated[str, Form(description="The job description as text.", examples=[examples.JOB_TEXT])] = "",
    job_file: Annotated[UploadFile | None, File(description="Or the job description as a PDF, DOCX, TXT or MD file.")] = None,
    cv_file: Annotated[UploadFile | None, File(description="Your current CV as a PDF, DOCX, TXT or MD file. A LinkedIn profile saved as PDF works too. Leave it out to build a CV from scratch.")] = None,
) -> SessionCreated:
    """Send a job description to build a CV from scratch, or add a CV to optimize it.

    The router picks the path from the input. Keep the returned token: every other request needs it
    in the X-Session-Token header. If you are signed in, the CV is saved to your account instead, and
    every other request needs your login.
    """
    request.app.state.session_limiter.check(request.client.host if request.client else "unknown")
    if user_id:
        await request.app.state.accounts.account(user_id)  # the account may have been deleted
    limit = service.settings.max_upload_bytes
    return await service.create(job_description, await read_upload(job_file, limit), await read_upload(cv_file, limit), user_id)


@router.get("/sessions/{session_id}", response_model=SessionState, tags=["Session"], summary="Read the session", responses=shows(examples.STATE) | errors(404))
async def get_session(session: Session, service: Service) -> SessionState:
    """Return the current stage, question, gap analysis and profile. Use it to resume after a page reload."""
    return await service.state(session.id)


@router.post(
    "/sessions/{session_id}/answers",
    response_model=SessionState,
    tags=["Interview"],
    summary="Answer the question",
    responses=shows(examples.REVIEW) | errors(400, 404, 409, 422, 503),
)
async def answer_question(body: Annotated[AnswerRequest, Body(openapi_examples=examples.ANSWERS)], session: Session, service: Service) -> SessionState:
    """Send an answer, say you have no such experience, or finish the interview early."""
    return await service.answer(session.id, session.path, body)


@router.put(
    "/sessions/{session_id}/profile",
    response_model=SessionState,
    tags=["Interview"],
    summary="Save the reviewed profile",
    responses=shows(examples.REVIEW) | errors(400, 404, 409, 422, 503),
)
async def save_profile(body: Annotated[ProfileUpdate, Body(openapi_examples=examples.PROFILES)], session: Session, service: Service) -> SessionState:
    """Save edits to the collected facts and add contact details."""
    return await service.save_profile(session.id, session.path, body.profile)


@router.post(
    "/sessions/{session_id}/generate",
    status_code=201,
    response_model=CVResult,
    tags=["CV"],
    summary="Generate the CV",
    responses=shows(examples.RESULT, 201) | errors(404, 409, 503),
)
async def generate(session: Session, service: Service) -> CVResult:
    """Write the CV, check every claim, score it and return it."""
    return await service.generate(session.id, session.path)


@router.get(
    "/sessions/{session_id}/report", response_model=CVResult, tags=["CV"], summary="Read the CV and its reports", responses=shows(examples.RESULT) | errors(404, 409)
)
async def report(session: Session, service: Service) -> CVResult:
    """Return the CV, ATS score, match level and change log."""
    return await service.result(session.id)


@router.get(
    "/sessions/{session_id}/activity",
    response_model=list[ActivityEvent],
    tags=["CV"],
    summary="See what the agents did",
    responses=shows(examples.ACTIVITY) | errors(404),
)
async def activity(session: Session, service: Service) -> list[ActivityEvent]:
    """Return every agent step in order, with every Fact-Checker verdict."""
    return await service.activity(session.id)


@router.post(
    "/sessions/{session_id}/cover-letter",
    status_code=201,
    response_model=CVResult,
    tags=["CV"],
    summary="Write a cover letter",
    responses=shows(examples.WITH_LETTER, 201) | errors(404, 409, 503),
)
async def cover_letter(session: Session, service: Service) -> CVResult:
    """Write a cover letter from the same facts, with the same fact check."""
    return await service.extra(session.id, session.path, "cover_letter_writer")


@router.get(
    "/sessions/{session_id}/cover-letter/{file_format}",
    tags=["Files"],
    summary="Download the cover letter",
    response_class=Response,
    responses=sends("The cover letter file.", MEDIA_TYPES["pdf"], MEDIA_TYPES["docx"]) | errors(404, 409, 422),
)
async def download_letter(file_format: Literal["pdf", "docx"], session: Session, service: Service, template: TemplateName = "classic", accent: Accent = "") -> Response:
    """Download the cover letter in the look of the chosen CV design."""
    content = await service.letter_file(session.id, file_format, template, accent)
    return Response(content, media_type=MEDIA_TYPES[file_format], headers={"Content-Disposition": f'attachment; filename="Cover-letter.{file_format}"'})


@router.post(
    "/sessions/{session_id}/interview-prep",
    status_code=201,
    response_model=CVResult,
    tags=["CV"],
    summary="Prepare for the interview",
    responses=shows(examples.WITH_PREP, 201) | errors(404, 409, 503),
)
async def interview_prep(session: Session, service: Service) -> CVResult:
    """Predict likely questions and suggest talking points from the user's own facts."""
    return await service.extra(session.id, session.path, "interview_coach")


@router.post(
    "/sessions/{session_id}/outreach",
    status_code=201,
    response_model=CVResult,
    tags=["CV"],
    summary="Write LinkedIn and recruiter texts",
    responses=shows(examples.WITH_OUTREACH, 201) | errors(404, 409, 503),
)
async def outreach(session: Session, service: Service) -> CVResult:
    """Write a LinkedIn headline, an About text and a message to a recruiter."""
    return await service.extra(session.id, session.path, "outreach_writer")


@router.put("/sessions/{session_id}/lines", response_model=CVResult, tags=["CV"], summary="Edit a line", responses=shows(examples.WITH_EDIT) | errors(400, 404, 409, 422))
async def edit_line(body: Annotated[LineEdit, Body(openapi_examples=examples.LINE_EDITS)], session: Session, service: Service) -> CVResult:
    """Change or remove one line of the finished CV or cover letter, and score the CV again."""
    return await service.edit_line(session.id, body)


@router.post("/sessions/{session_id}/reopen", response_model=SessionState, tags=["CV"], summary="Change the facts", responses=shows(examples.REVIEW) | errors(404, 409))
async def reopen(session: Session, service: Service) -> SessionState:
    """Go back to the review screen. The current CV is dropped and can be generated again."""
    return await service.reopen(session.id, session.path)


@router.get("/sessions/{session_id}/files", response_model=list[FileInfo], tags=["Files"], summary="List the files", responses=shows(examples.FILES) | errors(404, 409))
async def list_files(session: Session, service: Service) -> list[FileInfo]:
    """List the files you can download."""
    return await service.files(session.id)


@router.get(
    "/sessions/{session_id}/files/{file_format}",
    tags=["Files"],
    summary="Download the CV",
    response_class=Response,
    responses=sends("The CV file.", *MEDIA_TYPES.values()) | errors(404, 409, 422),
)
async def download(
    file_format: Literal["pdf", "docx", "txt", "json"], session: Session, service: Service, template: TemplateName = "classic", photo: bool = True, accent: Accent = ""
) -> Response:
    """Download the CV as PDF or DOCX in any design, as plain text for application forms, or as JSON Resume.

    With photo=false the saved photo is left out.
    """
    content = await service.file(session.id, file_format, template, photo, accent)
    return Response(content, media_type=MEDIA_TYPES[file_format], headers={"Content-Disposition": f'attachment; filename="CV.{file_format}"'})


@router.get(
    "/sessions/{session_id}/preview",
    tags=["Files"],
    summary="See the CV as a picture",
    response_class=Response,
    responses=sends("The pages as one picture.", "image/png") | errors(404, 409, 422),
)
async def preview(session: Session, service: Service, template: TemplateName = "classic", photo: bool = True, accent: Accent = "") -> Response:
    """Return the PDF's pages as one PNG, so the page can show the chosen design."""
    return Response(await service.file(session.id, "png", template, photo, accent), media_type="image/png", headers={"Cache-Control": "no-store"})


@router.get("/templates", response_model=list[TemplateInfo], tags=["Files"], summary="List the CV designs", responses=shows(examples.TEMPLATE_LIST))
async def templates() -> list[TemplateInfo]:
    """Every design, with its group and whether it is a safe choice for applicant tracking software."""
    return [TemplateInfo(id=key, name=t.name, about=t.about, group=t.group, ats_safe=t.ats_safe) for key, t in TEMPLATES.items()]


@router.put("/sessions/{session_id}/photo", status_code=204, tags=["Photo"], summary="Add a photo", responses=errors(400, 404, 413, 415))
async def save_photo(session: Session, service: Service, photo_file: Annotated[UploadFile, File(description="A JPG, PNG or WEBP picture.")]) -> Response:
    """Crop the picture to passport size (35 x 45 mm) and keep it. It is never sent to the AI model."""
    content = await read_upload(photo_file, service.settings.max_photo_bytes)
    if not content:
        raise BadInput("Please choose a photo.", code="empty_photo")
    await service.save_photo(session.id, content)
    return Response(status_code=204)


@router.get(
    "/sessions/{session_id}/photo", tags=["Photo"], summary="Read the photo", response_class=Response, responses=sends("The cropped photo.", "image/jpeg") | errors(404)
)
async def read_photo(session: Session, service: Service) -> Response:
    """Return the cropped photo, or 204 when there is none."""
    photo = await service.photo(session.id)
    return Response(photo, media_type="image/jpeg", headers={"Cache-Control": "no-store"}) if photo else Response(status_code=204)


@router.delete("/sessions/{session_id}/photo", status_code=204, tags=["Photo"], summary="Remove the photo", responses=errors(404))
async def delete_photo(session: Session, service: Service) -> Response:
    """Delete the photo and keep the rest of the session."""
    await service.delete_photo(session.id)
    return Response(status_code=204)


@router.delete("/sessions/{session_id}", status_code=204, tags=["Session"], summary="Delete the session", responses=errors(404))
async def delete_session(session: Session, service: Service) -> Response:
    """Delete the session, its CV and everything the user entered."""
    await service.delete(session.id)
    return Response(status_code=204)


@router.get("/metrics", tags=["Service"], summary="Monitoring numbers", responses=shows(examples.METRICS))
async def metrics(service: Service) -> dict:
    """Latency (p50 and p95), tokens, cost and error rate, per agent and per path. Holds no personal data."""
    return await service.metrics()


@router.get("/health", tags=["Service"], summary="Health check", responses=shows(examples.HEALTH))
async def health() -> dict:
    """Show that the service is running."""
    return {"status": "ok"}
