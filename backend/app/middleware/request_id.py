import logging
import re
import time
import uuid

from fastapi import FastAPI, Request

logger = logging.getLogger("app.access")

# A caller may supply its own id (handy for tracing across services), but only a short,
# plain token is accepted: anything else would be echoed into a response header and the logs.
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def setup_request_id(app: FastAPI) -> None:
    """Tag every request with an id (echoed in `X-Request-ID`) and write one access-log line."""

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        supplied = request.headers.get("x-request-id", "")
        request_id = supplied if _SAFE_ID.match(supplied) else uuid.uuid4().hex[:12]
        request.state.request_id = request_id
        start = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Cache-Control", "no-store") if request.url.path.startswith(
            "/api/v1"
        ) else None
        logger.info(
            "%s %s %s -> %s (%.0f ms)",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            (time.perf_counter() - start) * 1000,
        )
        return response
