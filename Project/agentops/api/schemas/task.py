import uuid
from datetime import datetime
from typing import Optional, Any, Dict, List
from pydantic import BaseModel, ConfigDict


# What the API accepts when creating a task
# payload is flexible — any JSON dict works
class TaskCreate(BaseModel):
    payload: Dict[str, Any]


# What the API returns — always includes all fields
# from_attributes=True lets Pydantic read SQLAlchemy model objects directly
class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    payload: Dict[str, Any]
    result: Optional[Dict[str, Any]] = None
    retry_count: int
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# What GET /tasks returns — list + total count for pagination
class TaskListResponse(BaseModel):
    tasks: List[TaskResponse]
    total: int
