import threading
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError

# Argon2id at OWASP's recommended minimum (19 MiB, t=2, p=1). The library default is 64 MiB
# per hash, which lets a burst of concurrent logins exhaust a small container's memory.
_hasher = PasswordHash((Argon2Hasher(memory_cost=19456, time_cost=2, parallelism=1),))


# Each Argon2 hash needs ~19 MiB of RAM. FastAPI runs sync endpoints on up to 40 threads, so a
# burst of logins could briefly need ~760 MiB per worker. Letting only a few hash at once caps
# that at ~76 MiB; the rest simply queue for a few milliseconds.
_hash_slots = threading.BoundedSemaphore(4)


def hash_password(password: str) -> str:
    with _hash_slots:
        return _hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    with _hash_slots:
        return _hasher.verify(password, hashed)


def create_access_token(user_id: int) -> tuple[str, int]:
    """Returns (token, expires_in_seconds)."""
    settings = get_settings()
    expires_in = settings.access_token_expire_minutes * 60
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm), expires_in


def decode_access_token(token: str) -> int:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
        return int(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError(
            "Your session has expired, please sign in again", code="token_expired"
        ) from None
    except (jwt.InvalidTokenError, ValueError):
        raise UnauthorizedError("Invalid authentication token", code="invalid_token") from None
