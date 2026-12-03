"""Authentication: credential check plus the refresh-token lifecycle (issue, rotate, revoke)."""

import hashlib
import logging
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError
from app.core.security import hash_password, verify_password
from app.core.text import PASSWORD_MAX_LENGTH, remove_spaces
from app.domains.auth.models import RefreshToken
from app.domains.users.models import User
from app.domains.users.service import get_by_email

logger = logging.getLogger(__name__)

# A just-rotated token that shows up again within this window is almost certainly two
# browser tabs racing, not theft: reject it, but don't kill the session family.
REUSE_GRACE = timedelta(seconds=10)


def authenticate(db: Session, email: str, password: str) -> User | None:
    password = remove_spaces(password)
    if len(password) > PASSWORD_MAX_LENGTH:  # no account has one; don't hash megabytes
        return None
    user = get_by_email(db, email)
    # Always verify, even for unknown users, to keep timing roughly constant.
    hashed = user.hashed_password if user else hash_password("dummy-password-1")
    ok = verify_password(password, hashed)
    return user if user and ok else None


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def issue(db: Session, user_id: int, family_id: str | None = None) -> str:
    settings = get_settings()
    raw = secrets.token_urlsafe(48)
    db.add(
        RefreshToken(
            user_id=user_id,
            token_hash=_hash(raw),
            family_id=family_id or str(uuid.uuid4()),
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    # Opportunistic cleanup keeps the table small without a background job.
    db.execute(delete(RefreshToken).where(RefreshToken.expires_at < datetime.now(UTC)))
    db.commit()
    return raw


def _revoke_family(db: Session, family_id: str) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    db.commit()


def rotate(db: Session, raw: str | None) -> tuple[User, str]:
    """Exchange a valid refresh token for a new one. Returns (user, new_raw_token)."""
    invalid = UnauthorizedError("Please sign in again", code="invalid_refresh")
    if not raw:
        raise invalid
    now = datetime.now(UTC)
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == _hash(raw)).one_or_none()
    if row is None:
        raise invalid
    if row.revoked_at is not None:
        if now - row.revoked_at > REUSE_GRACE:
            logger.warning("Refresh token reuse detected for user %s: revoking session family", row.user_id)
            _revoke_family(db, row.family_id)
        raise invalid
    if row.expires_at <= now:
        raise invalid
    user = db.get(User, row.user_id)
    if not user or not user.is_active:
        raise invalid

    # Compare-and-set so two concurrent refreshes can't both succeed.
    claimed = db.execute(
        update(RefreshToken)
        .where(RefreshToken.id == row.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    if claimed.rowcount == 0:
        db.rollback()
        raise invalid
    db.commit()
    return user, issue(db, user.id, family_id=row.family_id)


def revoke(db: Session, raw: str | None) -> None:
    """Logout: kill the whole session family this token belongs to."""
    if not raw:
        return
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == _hash(raw)).one_or_none()
    if row:
        _revoke_family(db, row.family_id)
