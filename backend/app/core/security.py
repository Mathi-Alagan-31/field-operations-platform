"""
Security primitives: password hashing + JWT encode/decode.

This module is PURE — no DB, no FastAPI. That makes it trivially unit-testable
and reusable from both the API and the Celery worker.

Password hashing — why bcrypt directly:
  - bcrypt is adaptive (cost factor) and salts automatically.
  - We skip passlib because passlib 1.7.4 + modern bcrypt raises
    `AttributeError: module 'bcrypt' has no attribute '__about__'`. Using the
    bcrypt API directly removes that whole class of version-conflict pain.
  - bcrypt truncates input at 72 bytes; we encode to utf-8 and rely on that limit
    (acceptable for passwords; document it if asked).

JWT — two token types:
  - access  (short-lived, 30 min): sent on every request.
  - refresh (long-lived, 7 days): used only to mint new access tokens.
  We tag each token with a "type" claim so a refresh token can't be replayed as
  an access token (and vice-versa).
"""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import settings


# ── Passwords ──────────────────────────────────────────────────────────────────
def hash_password(plain: str) -> str:
    """Return a salted bcrypt hash (safe to store in the DB)."""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Constant-time compare of a plaintext password against a stored hash."""
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


# ── JWT ──────────────────────────────────────────────────────────────────────--
def _create_token(subject: str, token_type: str, expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,            # the agent id (as a string — JWT 'sub' must be a string)
        "type": token_type,        # "access" | "refresh"
        "iat": now,                # issued-at
        "exp": now + expires_delta,  # expiry — PyJWT validates this automatically on decode
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_access_token(subject: str | int) -> str:
    return _create_token(
        str(subject),
        "access",
        timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def create_refresh_token(subject: str | int) -> str:
    return _create_token(
        str(subject),
        "refresh",
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )


def decode_token(token: str) -> dict:
    """
    Decode + validate a JWT. Raises jwt.PyJWTError (or a subclass like
    ExpiredSignatureError) on any problem — callers translate that into a 401.
    """
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
