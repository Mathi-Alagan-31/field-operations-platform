"""
Auth business logic. Keeps the route handlers thin: routes parse/return HTTP,
this module decides what's true. Pure-ish (only depends on a DB session).
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.agent import Agent


async def get_agent_by_email(db: AsyncSession, email: str) -> Agent | None:
    result = await db.execute(select(Agent).where(Agent.email == email))
    return result.scalar_one_or_none()


async def get_agent_by_id(db: AsyncSession, agent_id: int) -> Agent | None:
    # db.get() uses the identity map / PK lookup — the right call for "by id".
    return await db.get(Agent, agent_id)


async def authenticate(db: AsyncSession, email: str, password: str) -> Agent | None:
    """
    Return the agent iff email exists AND password matches AND account is active.

    SECURITY NOTE: we verify the password even when the agent is None-ish? No —
    here we short-circuit, which is a (minor) timing oracle: a missing email
    returns slightly faster than a wrong password. For this project it's
    acceptable; at scale you'd verify against a dummy hash to equalize timing.
    We return the SAME error message for both cases at the API layer regardless,
    so an attacker can't tell which of email/password was wrong.
    """
    agent = await get_agent_by_email(db, email)
    if agent is None:
        return None
    if not agent.is_active:
        return None
    if not verify_password(password, agent.hashed_password):
        return None
    return agent


async def create_agent(db: AsyncSession, name: str, email: str, password: str) -> Agent:
    agent = Agent(name=name, email=email, hashed_password=hash_password(password))
    db.add(agent)
    await db.commit()          # service owns the transaction boundary (see database.py)
    await db.refresh(agent)    # populate server-generated fields (id, created_at)
    return agent
