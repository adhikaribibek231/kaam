"""Domain exceptions. `app.middleware.error_handler` turns them into JSON responses."""

from typing import Any


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str, *, details: Any = None, code: str | None = None):
        super().__init__(message)
        self.message = message
        self.details = details
        if code:
            self.code = code


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"

    def __init__(self, retry_after: int):
        minutes = max(1, -(-retry_after // 60))
        wait = (
            f"{retry_after} seconds" if retry_after < 60 else f"{minutes} minute{'s' if minutes > 1 else ''}"
        )
        super().__init__(f"Too many attempts. Please try again in {wait}.")
        self.headers = {"Retry-After": str(retry_after)}


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"
