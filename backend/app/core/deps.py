"""
Shared FastAPI dependencies.

The star here is `get_current_agent`: the single gate that protects every
authenticated route. Put it in a route's signature and that route becomes
auth-required; leave it out and the route is public. That's the whole access
model, in one injectable function.

Flow:
  client sends   Authorization: Bearer <access_token>
  -> OAuth2PasswordBearer extracts the raw token string
  -> we decode+validate the JWT (signature, expiry, type)
  -> we load the Agent row and confirm it's still active
  -> the route receives a live Agent object as a parameter
"""
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_token
from app.models.agent import Agent
from app.services import auth_service

# tokenUrl is only used by Swagger UI's "Authorize" button to know where to POST
# credentials. It does NOT create the route — our /auth/login does.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

# Reused 401 so every failure path looks IDENTICAL to a caller (no info leak).
_credentials_exc = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


async def get_current_agent(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> Agent:
    try:
        payload = decode_token(token)
        # Reject a refresh token used where an access token is required.
        if payload.get("type") != "access":
            raise _credentials_exc
        agent_id = payload.get("sub")
        if agent_id is None:
            raise _credentials_exc
    except jwt.PyJWTError:
        # Covers expired, bad signature, malformed token — all map to one 401.
        raise _credentials_exc

    agent = await auth_service.get_agent_by_id(db, int(agent_id))
    if agent is None or not agent.is_active:
        raise _credentials_exc
    return agent
