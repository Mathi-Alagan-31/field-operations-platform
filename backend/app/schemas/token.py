"""Pydantic schemas for the auth token exchange."""
from pydantic import BaseModel


class TokenPair(BaseModel):
    """Returned by POST /auth/login."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"   # OAuth2 convention; clients send "Authorization: Bearer <t>"


class AccessToken(BaseModel):
    """Returned by POST /auth/refresh (we mint a fresh access token only)."""
    access_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    """Body for POST /auth/refresh."""
    refresh_token: str
