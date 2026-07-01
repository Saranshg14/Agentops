import uuid
import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as redis

from api.db import get_db
from api.redis_client import get_redis
from api.schemas.task import TaskCreate, TaskResponse, TaskListResponse
from api.services import task_service

# prefix means all routes here start with /tasks
router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("/", response_model=TaskResponse, status_code=201)
async def create_task(
    task_data: TaskCreate,
    db: AsyncSession = Depends(get_db),  # Database session
    r: redis.Redis = Depends(get_redis)   # Redis client for queueing
):
    """
    Create a new task AND enqueue it to Redis.
    
    Flow:
    1. Save task to Postgres (status=CREATED)
    2. Enqueue task ID to Redis queue
    3. Worker picks it up from queue
    4. Worker processes it (phase 3: runs agent)
    5. Worker updates status (QUEUED → RUNNING → COMPLETED)
    """
    # Step 1: Create task in database
    task = await task_service.create_task(db, task_data)
    
    # Step 2: Enqueue to Redis queue
    # The queue is a Redis list called "agentops:task:queue"
    # We push the task ID (UUID) to the queue
    try:
        await r.lpush("agentops:task:queue", str(task.id))
        # Update status to QUEUED (it's now waiting in the queue)
        await task_service.update_task_status(db, task.id, "QUEUED")
    except Exception as e:
        # If Redis fails, log it but don't crash the API
        # In production, you'd want to alert
        print(f"Warning: Failed to enqueue task {task.id}: {e}")
        # Keep the task status as CREATED so it can be retried manually
    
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
