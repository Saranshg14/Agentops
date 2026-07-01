import uuid
from sqlalchemy import Column, String, Integer, DateTime, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
from api.db import Base


class Task(Base):
    __tablename__ = "tasks"

    # UUID primary key — better than auto-increment for distributed systems
    # (you can generate the ID before inserting, which matters for queuing)
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # The state machine — this column drives everything
    # Values: CREATED → QUEUED → RUNNING → COMPLETED / FAILED / AWAITING_HUMAN
    status = Column(String(50), nullable=False, default="CREATED", index=True)

    # The input data for the agent — flexible JSON so any agent type can use it
    payload = Column(JSONB, nullable=False)

    # Whatever the agent produces at the end
    result = Column(JSONB, nullable=True)

    # How many times this task has been retried after failure
    retry_count = Column(Integer, default=0, nullable=False)

    # Human-readable error — populated when status = FAILED
    error_message = Column(Text, nullable=True)

    # Max retries before marking as FAILED_FINAL
    # Incremented each time the worker retries this task
    retry_count = Column(Integer, default=0, nullable=False)
    max_retries = Column(Integer, default=3, nullable=False)

    # Idempotency key — ensures the same task never runs twice
    # Even if the worker crashes and retries, this UUID prevents duplication
    idempotency_key = Column(String(100), unique=True, nullable=True, index=True)

    # Timestamps — server_default means Postgres sets these, not Python
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
