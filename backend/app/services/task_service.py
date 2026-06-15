"""
Task business logic, including the Redis cache-aside layer.

CACHE STRATEGY (the interview talking point):
  - WHAT we cache: an agent's task LIST. It's read on every app foreground/pull,
    changes rarely, and is small. High read:write ratio => ideal cache candidate.
  - WHAT we DON'T cache: location history (append-only, huge, queried only by
    reports) and anything we need strongly consistent.
  - KEY: tasks:agent:{id}  — one cache entry per agent.
  - TTL: 60s. A short TTL bounds staleness without us having to invalidate on
    every possible write path. It's a safety net.
  - INVALIDATION: on any write to an agent's tasks we DELETE the key (write-through
    invalidation). So a status change is visible immediately, not after 60s.
    TTL + explicit invalidation together = fresh data, with the TTL as backstop
    for writes we might add later and forget to invalidate.

This is "cache-aside": the application, not Redis, owns the read-through and
invalidation logic.
"""
import json

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.task import Task
from app.schemas.task import TaskOut


def _cache_key(agent_id: int) -> str:
    return f"tasks:agent:{agent_id}"


async def list_tasks_for_agent(
    db: AsyncSession, redis: Redis, agent_id: int
) -> list[TaskOut]:
    key = _cache_key(agent_id)

    # 1) Try cache.
    cached = await redis.get(key)
    if cached is not None:
        # Stored as a JSON array of task dicts. Rebuild typed schema objects.
        return [TaskOut(**item) for item in json.loads(cached)]

    # 2) Cache miss -> hit Postgres.
    result = await db.execute(
        select(Task)
        .where(Task.assigned_agent_id == agent_id)
        .order_by(Task.created_at.desc())
    )
    tasks = [TaskOut.model_validate(t) for t in result.scalars().all()]

    # 3) Populate cache with a TTL. mode="json" makes datetimes/enums JSON-safe.
    payload = json.dumps([t.model_dump(mode="json") for t in tasks])
    await redis.set(key, payload, ex=settings.TASKS_CACHE_TTL)
    return tasks


async def create_task(
    db: AsyncSession, redis: Redis, title: str, description: str | None, assigned_agent_id: int
) -> Task:
    """Assign a new task to an agent and invalidate that agent's cached list."""
    task = Task(title=title, description=description, assigned_agent_id=assigned_agent_id)
    db.add(task)
    await db.commit()
    await db.refresh(task)
    await redis.delete(_cache_key(assigned_agent_id))   # the new task must show up now
    return task


async def update_task_status(
    db: AsyncSession, redis: Redis, task_id: int, agent_id: int, status
) -> Task | None:
    """
    Update status — but only if the task belongs to THIS agent (authorization at
    the data layer, so a stolen task_id from another agent can't be mutated).
    Returns None if not found / not owned.
    """
    task = await db.get(Task, task_id)
    if task is None or task.assigned_agent_id != agent_id:
        return None

    task.status = status
    await db.commit()
    await db.refresh(task)

    # Invalidate the agent's cached list so the next read reflects the change now.
    await redis.delete(_cache_key(agent_id))
    return task
