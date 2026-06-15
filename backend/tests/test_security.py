"""
Unit tests for the auth core. No DB, no Redis — these are pure functions, which
is exactly why we kept security.py dependency-free. Run: `pytest tests/test_security.py`.
"""
import time

import jwt
import pytest

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip():
    h = hash_password("s3cret-pw")
    assert h != "s3cret-pw"          # never stored in plaintext
    assert verify_password("s3cret-pw", h) is True
    assert verify_password("wrong", h) is False


def test_password_hash_is_salted():
    # Same password hashed twice => different hashes (random salt), both verify.
    a, b = hash_password("pw"), hash_password("pw")
    assert a != b
    assert verify_password("pw", a) and verify_password("pw", b)


def test_access_token_has_correct_type_and_subject():
    token = create_access_token(42)
    claims = decode_token(token)
    assert claims["sub"] == "42"     # subject is stringified id
    assert claims["type"] == "access"


def test_refresh_token_type_is_distinct():
    claims = decode_token(create_refresh_token(7))
    assert claims["type"] == "refresh"


def test_tampered_token_is_rejected():
    token = create_access_token(1)
    tampered = token[:-2] + ("aa" if not token.endswith("aa") else "bb")
    with pytest.raises(jwt.PyJWTError):
        decode_token(tampered)


def test_expired_token_is_rejected(monkeypatch):
    # Force a negative expiry so the token is born expired.
    from app.core import security

    monkeypatch.setattr(security.settings, "ACCESS_TOKEN_EXPIRE_MINUTES", -1)
    expired = security.create_access_token(1)
    time.sleep(0.01)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_token(expired)
