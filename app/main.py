"""Application entry point: start-up, error handling, request ids and the frontend files."""

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import RequestResponseEndpoint

from app.api.account_routes import router as account_router
from app.api.dependencies import RateLimiter, client_address
from app.api.routes import router
from app.config import Settings, get_settings
from app.errors import AppError
from app.llm.client import LLMClient, create_client
from app.services.accounts import AccountService
from app.services.session_service import SessionService
from app.storage.checkpoints import open_checkpointer
from app.storage.store import Store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
# At debug level these libraries log whole requests and database rows, which hold CV text.
# Setting their level here keeps them quiet even if someone turns on debug logging for the app.
for library in ("aiosqlite", "httpx2", "httpcore2", "psycopg", "python_multipart"):
    logging.getLogger(library).setLevel(logging.WARNING)
log = logging.getLogger("cv_builder")
FRONTEND = Path(__file__).parent.parent / "frontend" / "dist"


def error_response(request: Request, status: int, code: str, message: str) -> JSONResponse:
    """Every error leaves the API in this one shape."""
    request_id = getattr(request.state, "request_id", "")
    return JSONResponse({"code": code, "message": message, "request_id": request_id}, status_code=status)


def create_app(settings: Settings | None = None, llm: LLMClient | None = None) -> FastAPI:
    """Build the app. Tests pass their own settings and a fake model."""
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Open the storage at start-up and close everything at shutdown."""
        store, client = Store(settings), llm or create_client(settings)
        app.state.accounts = AccountService(settings, store)
        await store.setup()
        async with open_checkpointer(settings) as checkpointer:
            app.state.service = SessionService(settings, client, store, checkpointer)
            yield
            await app.state.service.close()
        if hasattr(client, "close"):
            await client.close()

    app = FastAPI(
        title="Proovita",
        version="1.0.0",
        description="Five agents write a CV for one job from the user's own facts. Nothing is invented.",
        lifespan=lifespan,
    )
    app.state.session_limiter = RateLimiter(settings.sessions_per_hour, 3600)
    app.state.job_page_limiter = RateLimiter(settings.job_pages_per_hour, 3600)
    app.state.login_limiter = RateLimiter(settings.logins_per_quarter_hour, 900)
    app.state.job_page_transport = None  # tests put a pretend internet here
    request_limiter = RateLimiter(settings.requests_per_minute, 60)

    @app.middleware("http")
    async def handle_request(request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Give each request an id, apply the rate limit and log the result without any content."""
        request.state.request_id = uuid.uuid4().hex[:12]
        started = time.perf_counter()
        is_api = request.url.path.startswith("/api/") and not request.url.path.endswith("/health")
        try:
            if is_api:
                request_limiter.check(client_address(request))
            response = await call_next(request)
        except AppError as error:
            response = error_response(request, error.status, error.code, error.message)
        except Exception as error:
            # Log the type only. The message or the traceback could contain CV text.
            log.error("request=%s unexpected %s", request.state.request_id, type(error).__name__)
            response = error_response(request, 500, "internal_error", "Something went wrong on our side. Please try again.")
        response.headers["X-Request-ID"] = request.state.request_id
        if request.url.path.startswith("/assets/") and response.status_code < 400:
            # Vite puts a hash of the content in these file names, so a browser may keep them for good.
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        if is_api:
            route = request.scope.get("route")  # the pattern, so session ids stay out of the log
            took = int((time.perf_counter() - started) * 1000)
            log.info("request=%s %s %s status=%d ms=%d", request.state.request_id, request.method, getattr(route, "path", "-"), response.status_code, took)
        return response

    @app.exception_handler(AppError)
    async def on_app_error(request: Request, error: AppError) -> JSONResponse:
        """Turn an application error into the standard error response."""
        return error_response(request, error.status, error.code, error.message)

    @app.exception_handler(RequestValidationError)
    async def on_invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        """Report the first invalid field in the standard error shape."""
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"][1:])
        return error_response(request, 422, "invalid_request", f"{where}: {first['msg']}" if where else first["msg"])

    app.include_router(router)
    app.include_router(account_router)
    if FRONTEND.exists():  # built by "npm run build"; during development Vite serves the frontend
        app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
    return app


app = create_app()
