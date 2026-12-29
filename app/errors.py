"""Application errors. Each one knows its HTTP status, so routes never build error responses."""


class AppError(Exception):
    """Base class: a stable code for programs and a message for people."""

    status = 500
    code = "internal_error"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        """Keep the message, and use a more exact code if one is given."""
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class BadInput(AppError):
    """400: empty text, not a job description, or a CV with no readable text."""

    status, code = 400, "bad_input"


class NotSignedIn(AppError):
    """401: no valid login, or a wrong email or password."""

    status, code = 401, "not_signed_in"


class NotFound(AppError):
    """404: unknown session or file. A wrong token also gives 404, so ids cannot be guessed."""

    status, code = 404, "not_found"


class WrongStage(AppError):
    """409: the action is not allowed at this point in the session."""

    status, code = 409, "wrong_stage"


class FileTooLarge(AppError):
    """413: the upload is over the size limit."""

    status, code = 413, "file_too_large"


class UnsupportedFile(AppError):
    """415: the file is not a type we can read."""

    status, code = 415, "unsupported_file"


class RateLimited(AppError):
    """429: too many requests from one client."""

    status, code = 429, "rate_limited"


class ServiceUnavailable(AppError):
    """503: the AI provider or the database is down or too slow, or the AI returned unusable output."""

    status, code = 503, "ai_unavailable"
