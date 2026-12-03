from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core import rate_limit
from app.core.exceptions import UnauthorizedError
from app.core.text import remove_spaces
from app.db.session import DbSession
from app.domains.auth import service
from app.domains.auth.cookies import REFRESH_COOKIE, clear_auth_cookies, set_auth_cookies
from app.domains.auth.dependencies import CurrentUser
from app.domains.auth.schemas import RegisterRequest
from app.domains.users import service as users
from app.domains.users.models import User
from app.domains.users.schemas import UserOut

router = APIRouter(prefix="/auth", tags=["Authentication"])

RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def _start_session(response: Response, db: DbSession, user: User) -> User:
    set_auth_cookies(response, user.id, service.issue(db, user.id))
    return user


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, request: Request, response: Response, db: DbSession):
    """Create a customer account and sign in (sets httpOnly cookies). Admins come from the seed script."""
    rate_limit.enforce("register", rate_limit.get_client_ip(request), limit=10, window_seconds=3600)
    user = users.create_user(db, email=data.email, full_name=data.full_name, password=data.password)
    return _start_session(response, db, user)


@router.post("/login", response_model=UserOut)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], request: Request, response: Response, db: DbSession
):
    """Form fields: `username` (the email) and `password`. Sets httpOnly cookies."""
    # Two independent brakes: one IP can't try many accounts, and one account can't be
    # guessed at from many IPs. (A side effect: someone can briefly lock out a known email.)
    rate_limit.enforce("login-ip", rate_limit.get_client_ip(request), limit=20, window_seconds=300)
    # Normalised once, so spaced variants of an email share one counter.
    email = remove_spaces(form.username).lower()
    rate_limit.enforce("login-email", email[:254], limit=8, window_seconds=900)
    user = service.authenticate(db, email, form.password)
    if not user:
        raise UnauthorizedError("Incorrect email or password", code="invalid_credentials")
    if not user.is_active:
        raise UnauthorizedError("This account has been disabled", code="account_disabled")
    return _start_session(response, db, user)


@router.post("/refresh", response_model=UserOut)
def refresh(request: Request, response: Response, db: DbSession, refresh_token: RefreshCookie = None):
    """Rotate the refresh token and issue a fresh access token."""
    rate_limit.enforce("refresh", rate_limit.get_client_ip(request), limit=60, window_seconds=300)
    try:
        user, new_token = service.rotate(db, refresh_token)
    except UnauthorizedError:
        clear_auth_cookies(response)
        raise
    set_auth_cookies(response, user.id, new_token)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(db: DbSession, refresh_token: RefreshCookie = None):
    service.revoke(db, refresh_token)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_auth_cookies(response)
    return response


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user
