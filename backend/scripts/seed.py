"""
Seed demo data so the app is usable immediately after migration.

Run (with DB up + migrated):
    python -m scripts.seed

Creates 3 agents (password: "password123") and a few tasks each. Idempotent:
re-running skips agents that already exist.
"""
import asyncio

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.agent import Agent
from app.models.task import Task

DEMO_AGENTS = [
    {"name": "Asha Field", "email": "asha@fieldops.dev"},
    {"name": "Ravi Onsite", "email": "ravi@fieldops.dev"},
    {"name": "Meera Routes", "email": "meera@fieldops.dev"},
]
DEMO_PASSWORD = "password123"


async def main() -> None:
    async with AsyncSessionLocal() as db:
        for spec in DEMO_AGENTS:
            existing = await db.scalar(select(Agent).where(Agent.email == spec["email"]))
            if existing:
                print(f"skip  {spec['email']} (exists)")
                continue
            agent = Agent(
                name=spec["name"],
                email=spec["email"],
                hashed_password=hash_password(DEMO_PASSWORD),
            )
            db.add(agent)
            await db.flush()  # get agent.id without a full commit yet
            db.add_all([
                Task(title=f"Site visit #{agent.id}-1", description="Install router", assigned_agent_id=agent.id),
                Task(title=f"Site visit #{agent.id}-2", description="Signal survey", assigned_agent_id=agent.id),
            ])
            print(f"created {spec['email']} (id pending commit)")
        await db.commit()
    print(f"\nDone. Log in with any email above / password: {DEMO_PASSWORD}")


if __name__ == "__main__":
    asyncio.run(main())
