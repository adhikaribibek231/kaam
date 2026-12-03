from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password


def test_password_hashing_roundtrip():
    hashed = hash_password("Secret123")
    assert hashed != "Secret123"
    assert verify_password("Secret123", hashed)
    assert not verify_password("secret123", hashed)


def test_access_token_roundtrip():
    token, expires_in = create_access_token(42)
    assert decode_access_token(token) == 42
    assert expires_in == get_settings().access_token_expire_minutes * 60


def test_tampered_and_expired_tokens_are_rejected():
    s = get_settings()
    with pytest.raises(UnauthorizedError) as bad:
        decode_access_token("not.a.token")
    assert bad.value.code == "invalid_token"
    old = jwt.encode(
        {"sub": "1", "exp": datetime.now(UTC) - timedelta(seconds=1)}, s.secret_key, algorithm=s.jwt_algorithm
    )
    with pytest.raises(UnauthorizedError) as expired:
        decode_access_token(old)
    assert expired.value.code == "token_expired"
    forged = jwt.encode(
        {"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1)},
        "wrong-secret-key-0123456789-0123456789",
        algorithm="HS256",
    )
    with pytest.raises(UnauthorizedError):
        decode_access_token(forged)
