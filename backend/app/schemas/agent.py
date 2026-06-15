"""Pydantic schemas for agents — the API's public contract.

Schemas are SEPARATE from ORM models on purpose:
  - The ORM model has hashed_password; the API must NEVER serialize that.
  - Input shape (AgentCreate) differs from output shape (AgentOut).
This separation is also your 'Pydantic = validation + documentation' interview point.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class AgentCreate(BaseModel):
    name: str
    email: EmailStr        # validates it's actually an email before it reaches the DB
    password: str          # plaintext IN; we hash it in the service, never store it


class AgentOut(BaseModel):
    # from_attributes=True lets us build this straight from a SQLAlchemy ORM object
    # (FastAPI calls AgentOut.model_validate(orm_agent)). Note: no password field
    # exists here, so it's impossible to leak the hash through this schema.
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    is_active: bool
    created_at: datetime
