from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip():
    password = "S3cure-Passw0rd!"
    hashed = hash_password(password)
    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("wrong-password", hashed)


def test_verify_password_handles_invalid_hash():
    assert not verify_password("anything", "not-a-bcrypt-hash")


def test_access_token_contains_subject_and_role():
    token, expires_in = create_access_token("user-123", "admin")
    payload = decode_access_token(token)
    assert payload["sub"] == "user-123"
    assert payload["role"] == "admin"
    assert expires_in > 0


def test_expired_token_is_rejected():
    expired = jwt.encode(
        {
            "sub": "user-123",
            "role": "user",
            "exp": datetime.now(UTC) - timedelta(seconds=5),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(HTTPException) as exc_info:
        decode_access_token(expired)
    assert exc_info.value.status_code == 401


def test_tampered_token_is_rejected():
    token, _ = create_access_token("user-123", "user")
    with pytest.raises(HTTPException) as exc_info:
        decode_access_token(token + "x")
    assert exc_info.value.status_code == 401
