"""httpOnly auth cookies: JavaScript can never read the tokens, so XSS can't steal them."""

from fastapi import Response

from app.core.config import get_settings
from app.core.security import create_access_token

ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"
# The refresh cookie is only ever sent to the auth endpoints, never with normal API calls.
REFRESH_PATH = "/api/v1/auth"


def set_auth_cookies(response: Response, user_id: int, refresh_token: str) -> None:
    s = get_settings()
    common = {"httponly": True, "secure": s.cookie_secure, "samesite": s.cookie_samesite}
    access, expires_in = create_access_token(user_id)
    response.set_cookie(ACCESS_COOKIE, access, max_age=expires_in, path="/", **common)
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=s.refresh_token_expire_days * 86400,
        path=REFRESH_PATH,
        **common,
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH)
