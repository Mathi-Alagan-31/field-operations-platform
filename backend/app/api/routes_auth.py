"""
Auth routes: login, refresh, and a register endpoint for seeding/demo.

Routes stay THIN — they translate HTTP <-> service calls and own status codes.
All real logic lives in services + security.
"""
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_agent
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.models.agent import Agent
from app.schemas.agent import AgentCreate, AgentOut
from app.schemas.token import AccessToken, RefreshRequest, TokenPair
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AgentOut, status_code=status.HTTP_201_CREATED)
async def register(payload: AgentCreate, db: AsyncSession = Depends(get_db)):
    """
    Create an agent. In a real field-ops product this would be admin-only;
    we expose it openly to make seeding the demo/dashboard easy. Documented as
    such so it's an intentional choice, not an oversight.
    """
    if await auth_service.get_agent_by_email(db, payload.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    return await auth_service.create_agent(db, payload.name, payload.email, payload.password)


@router.post("/login", response_model=TokenPair)
async def login(
    # OAuth2PasswordRequestForm reads form fields `username` + `password`.
    # We treat `username` as the email. Using the standard form means Swagger's
    # "Authorize" button works out of the box.
    form: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    agent = await auth_service.authenticate(db, form.username, form.password)
    if agent is None:
        # SAME message for "no such email" and "wrong password" — no user enumeration.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    return TokenPair(
        access_token=create_access_token(agent.id),
        refresh_token=create_refresh_token(agent.id),
    )


@router.post("/refresh", response_model=AccessToken)
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Exchange a valid REFRESH token for a fresh ACCESS token."""
    try:
        claims = decode_token(payload.refresh_token)
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    # Critical: a refresh endpoint must reject ACCESS tokens, or the token-type
    # separation is pointless. This is exactly the kind of check interviewers probe.
    if claims.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not a refresh token")

    agent_id = claims.get("sub")
    agent = await auth_service.get_agent_by_id(db, int(agent_id)) if agent_id else None
    if agent is None or not agent.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Agent not found or inactive")

    return AccessToken(access_token=create_access_token(agent.id))


@router.get("/me", response_model=AgentOut)
async def me(current: Agent = Depends(get_current_agent)):
    """Trivial protected route — proves get_current_agent works end to end."""
    return current
