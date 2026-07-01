import asyncio
import logging
import uuid
from datetime import datetime
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

from api.models.task import Task
from api.db import Base
from api.services import task_service

# Configure logging — each log line shows timestamp, level, message
logging.basicConfig(
    format='%(asctime)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Database connection for the worker
DATABASE_URL = "postgresql+asyncpg://postgres:postgres@db:5432/agentops"
engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def process_task(task_id: str):
    """
    This is the main worker function.
    It gets called by ARQ when there's a job in the queue.
    
    The flow:
    1. Fetch task from database
    2. Update status to RUNNING
    3. Simulate the agent work (Phase 3 we'll replace this with LangGraph)
    4. Update status to COMPLETED
    5. If anything fails, update to FAILED and ARQ will retry
    """
    async with AsyncSessionLocal() as db:
        logger.info(f"[Worker] Processing task {task_id}")

        # Step 1: Get the task
        task = await task_service.get_task(db, uuid.UUID(task_id))
        if not task:
            logger.error(f"[Worker] Task {task_id} not found in database")
            return {"error": "Task not found"}

        try:
            # Step 2: Update status to RUNNING
            await task_service.update_task_status(db, task.id, "RUNNING")
            logger.info(f"[Worker] Task {task_id} status: RUNNING")

            # Step 3: Simulate the agent work
            # In Phase 3, this becomes actual LangGraph execution
            logger.info(f"[Worker] Starting mock agent work for task {task_id}")
            await simulate_agent_work(task)

            # Step 4: Update status to COMPLETED
            await task_service.update_task_status(db, task.id, "COMPLETED")
            logger.info(f"[Worker] Task {task_id} status: COMPLETED ✓")
            return {"status": "completed", "task_id": task_id}

        except Exception as e:
            # Step 5: If anything fails, log it and mark as FAILED
            logger.error(f"[Worker] Task {task_id} failed: {str(e)}")
            error_msg = f"Agent execution failed: {str(e)}"
            await task_service.update_task_status(db, task.id, "FAILED", error_msg)
            # Re-raise so ARQ knows to retry
            raise


async def simulate_agent_work(task: Task):
    """
    Mock agent work — simulates what LangGraph will do in Phase 3.
    
    For now, just:
    - Extract name from payload
    - Simulate API calls (sleep)
    - Store results
    
    In Phase 3: Replace with actual LangGraph nodes (enrich, score, draft, send)
    """
    payload = task.payload
    name = payload.get("name", "Unknown")
    email = payload.get("email", "unknown@example.com")
    company = payload.get("company", "Unknown Corp")

    logger.info(f"[Agent] Enriching lead: {name} from {company}")
    await asyncio.sleep(2)  # Simulate API call to Clearbit

    logger.info(f"[Agent] Scoring lead: {name}")
    score = 85  # Mock score
    await asyncio.sleep(1)  # Simulate scoring logic

    logger.info(f"[Agent] Drafting email to {email}")
    draft = f"Hi {name}, we noticed {company} is growing fast..."
    await asyncio.sleep(1)  # Simulate GPT-4o call

    logger.info(f"[Agent] Task complete for {name}")

    # Store results in task (will be persisted to DB)
    # In Phase 3, this is the full agent state
    # task.result = {
    #     "enriched": {...},
    #     "score": score,
    #     "draft_email": draft
    # }


async def main():
    """
    This runs the worker loop.
    It connects to Redis and waits for jobs.
    """
    logger.info("[Worker] Starting task worker...")
    logger.info("[Worker] Waiting for jobs in Redis queue...")

    # We'll implement the actual job listening in Phase 2 continuation
    # For now, this is just the skeleton


if __name__ == "__main__":
    asyncio.run(main())
