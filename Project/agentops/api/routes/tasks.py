import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.db import get_db
from api.schemas.task import TaskCreate, TaskResponse, TaskListResponse
from api.services import task_service

# prefix means all routes here start with /tasks
router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("/", response_model=TaskResponse, status_code=201)
async def create_task(
    task_data: TaskCreate,
    db: AsyncSession = Depends(get_db)  # FastAPI injects the DB session here
):
    """
    Create a new task.

    In Phase 2, this will also enqueue the task to Redis.
    For now it just saves to Postgres and returns the task with status=CREATED.
    """
    task = await task_service.create_task(db, task_data)
    return task


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """Fetch a task by its UUID. Returns 404 if not found."""
    task = await task_service.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return task


@router.get("/", response_model=TaskListResponse)
async def list_tasks(
    status: Optional[str] = Query(None, description="Filter by status: CREATED, QUEUED, RUNNING, COMPLETED, FAILED"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    """
    List all tasks with optional filtering and pagination.

    Example: GET /tasks?status=FAILED&limit=10
    """
    tasks, total = await task_service.list_tasks(db, status, limit, offset)
    return TaskListResponse(tasks=tasks, total=total)
