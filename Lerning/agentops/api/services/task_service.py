import uuid
from typing import Optional, Tuple, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from api.models.task import Task
from api.schemas.task import TaskCreate


async def create_task(db: AsyncSession, task_data: TaskCreate) -> Task:
    """Create a new task and save it to the database."""
    task = Task(payload=task_data.payload)
    db.add(task)
    await db.commit()        # writes to postgres
    await db.refresh(task)   # re-reads from postgres so we get server-generated values (timestamps, etc.)
    return task


async def get_task(db: AsyncSession, task_id: uuid.UUID) -> Optional[Task]:
    """Fetch a single task by ID. Returns None if not found."""
    result = await db.execute(
        select(Task).where(Task.id == task_id)
    )
    return result.scalar_one_or_none()


async def list_tasks(
    db: AsyncSession,
    status: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> Tuple[List[Task], int]:
    """
    Fetch paginated list of tasks with optional status filter.
    Returns (tasks, total_count) — total_count is for the frontend to show pagination.
    """
    query = select(Task).order_by(Task.created_at.desc())
    count_query = select(func.count(Task.id))

    if status:
        query = query.where(Task.status == status)
        count_query = count_query.where(Task.status == status)

    query = query.limit(limit).offset(offset)

    tasks_result = await db.execute(query)
    count_result = await db.execute(count_query)

    return tasks_result.scalars().all(), count_result.scalar()


async def update_task_status(
    db: AsyncSession,
    task_id: uuid.UUID,
    status: str,
    error_message: Optional[str] = None
) -> Optional[Task]:
    """Update a task's status. Used by the worker in Phase 2."""
    task = await get_task(db, task_id)
    if not task:
        return None

    task.status = status
    if error_message:
        task.error_message = error_message

    await db.commit()
    await db.refresh(task)
    return task
