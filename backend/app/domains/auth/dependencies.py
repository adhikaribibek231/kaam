from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Request
from fastapi.security import APIKeyCookie

from app.core.config import get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import DbSession
from app.domains.users.models import Role, User

# Declares cookie auth in the OpenAPI schema; auto_error off so we can return our own 401 shape.
cookie_scheme = APIKeyCookie(name="access_token", auto_error=False)


def get_current_user(db: DbSession, token: Annotated[str | None, Depends(cookie_scheme)]) -> User:
    if not token:
        raise UnauthorizedError("Not authenticated", code="not_authenticated")
    user = db.get(User, decode_access_token(token))
    # Re-check the DB on each request so deactivation takes effect immediately.
    if not user or not user.is_active:
        raise UnauthorizedError("Account not found or disabled", code="invalid_token")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != Role.ADMIN:
        raise ForbiddenError("Administrator access required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def csrf_protect(request: Request) -> None:
    """CSRF defence for cookie auth, on top of SameSite=Lax cookies.

    A state-changing request that a browser says came from another site is refused.
    Browsers label every request with `Sec-Fetch-Site` and attackers' pages can't change it.
    Older browsers without that header fall back to comparing `Origin` with our own host.
    Requests with neither header (curl, scripts, tests) aren't browser-driven, so there is no
    ambient cookie to abuse and they pass. Swagger UI is same-origin, so it works untouched.
    """
    if request.method not in UNSAFE_METHODS:
        return
    site = request.headers.get("sec-fetch-site")
    if site is not None:
        if site in ("same-origin", "none"):
            return
        raise ForbiddenError("Cross-site request blocked", code="csrf_failed")
    origin = request.headers.get("origin")
    if origin is None:
        return
    # Behind the Next.js proxy the original host arrives in X-Forwarded-Host.
    hosts = {request.headers.get("host"), request.headers.get("x-forwarded-host")}
    if urlsplit(origin).netloc in hosts or origin in get_settings().cors_origin_list:
        return
    raise ForbiddenError("Cross-site request blocked", code="csrf_failed")
