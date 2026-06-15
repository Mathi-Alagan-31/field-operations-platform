"""Task routes — all protected by get_current_agent."""
from fastapi import APIRouter, Depends, HTTPException, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_agent
from app.core.redis_client import get_redis
from app.models.agent import Agent
from app.schemas.task import TaskCreate, TaskOut, TaskStatusUpdate
from app.services import auth_service, task_service

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
async def assign_task(
    payload: TaskCreate,
    current: Agent = Depends(get_current_agent),   # any authenticated agent can assign (demo); real life: admin role
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    """Create + assign a task to an agent."""
    if await auth_service.get_agent_by_id(db, payload.assigned_agent_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignee not found")
    return await task_service.create_task(
        db, redis, payload.title, payload.description, payload.assigned_agent_id
    )


@router.get("", response_model=list[TaskOut])
async def list_my_tasks(
    current: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    """Tasks assigned to the authenticated agent (Redis-cached, 60s TTL)."""
    return await task_service.list_tasks_for_agent(db, redis, current.id)


@router.patch("/{task_id}/status", response_model=TaskOut)
async def update_my_task_status(
    task_id: int,
    payload: TaskStatusUpdate,
    current: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    """Agent updates the status of one of THEIR tasks (e.g. -> in_progress -> completed)."""
    task = await task_service.update_task_status(
        db, redis, task_id, current.id, payload.status
    )
    if task is None:
        # 404 (not 403) so we don't reveal whether the task exists for another agent.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task
