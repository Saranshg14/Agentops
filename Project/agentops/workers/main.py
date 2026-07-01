"""
Worker process that listens to the Redis queue and processes tasks.

This runs in a separate container from the API.
API: Creates tasks, enqueues them to Redis
Worker: Dequeues, processes, updates status
"""
import asyncio
import logging
import uuid
import os
from datetime import datetime
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
import redis.asyncio as redis

from api.models.task import Task
from api.services import task_service

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Database setup
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/agentops"
)
engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

# Redis setup
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
QUEUE_NAME = "agentops:task:queue"
MAX_RETRIES = 3


async def process_task_from_queue(task_id: str, db: AsyncSession):
    """
    Process a single task.
    
    This is where the actual agent work happens.
    Currently simulated, but Phase 3 will replace with LangGraph.
    """
    logger.info(f"[Worker] Processing task {task_id}")

    try:
        # Get task from database
        task = await task_service.get_task(db, uuid.UUID(task_id))
        if not task:
            logger.error(f"[Worker] Task {task_id} not found")
            return False

        # Check if already processed (idempotency)
        if task.status in ["COMPLETED", "FAILED_FINAL"]:
            logger.info(f"[Worker] Task {task_id} already {task.status}, skipping")
            return True

        # Update status to RUNNING
        await task_service.update_task_status(db, task.id, "RUNNING")
        logger.info(f"[Worker] Task {task_id} status → RUNNING")

        # Simulate agent work (Phase 3: LangGraph here)
        await simulate_agent_work(task)

        # Update status to COMPLETED
        await task_service.update_task_status(db, task.id, "COMPLETED")
        logger.info(f"[Worker] Task {task_id} status → COMPLETED ✓")
        return True

    except Exception as e:
        logger.error(f"[Worker] Task {task_id} failed: {str(e)}")
        # Update status to FAILED (will be retried by caller)
        await task_service.update_task_status(db, task.id, "FAILED", str(e))
        return False


async def simulate_agent_work(task: Task):
    """
    Mock agent work - simulates enrichment, scoring, drafting.
    
    In Phase 3: Replace with actual LangGraph execution.
    """
    payload = task.payload
    name = payload.get("name", "Unknown")
    company = payload.get("company", "Unknown Corp")

    logger.info(f"[Agent] Enriching lead: {name} from {company}")
    await asyncio.sleep(1)  # Simulate Clearbit API call

    logger.info(f"[Agent] Scoring lead: {name}")
    await asyncio.sleep(0.5)  # Simulate scoring logic

    logger.info(f"[Agent] Drafting email to {name}")
    await asyncio.sleep(0.5)  # Simulate GPT-4o call


async def worker_loop():
    """
    Main worker loop.
    
    Continuously listens to Redis queue:
    1. BRPOP blocks and waits for a task ID to arrive
    2. Pops from the RIGHT side (FIFO order)
    3. Processes it
    4. If it fails, retries up to MAX_RETRIES times
    """
    r = await redis.from_url(REDIS_URL, decode_responses=True)
    logger.info(f"[Worker] Connected to Redis at {REDIS_URL}")
    logger.info(f"[Worker] Listening to queue: {QUEUE_NAME}")

    while True:
        try:
            # BRPOP: Block and wait for a task ID to arrive
            # Timeout=0 means wait forever
            # Returns [queue_name, task_id]
            result = await r.brpop(QUEUE_NAME, timeout=0)

            if result:
                queue_name, task_id = result
                logger.info(f"[Worker] Dequeued task: {task_id}")

                # Get a database session for this task
                async with AsyncSessionLocal() as db:
                    # Retry loop: if task fails, retry up to MAX_RETRIES times
                    retry_count = 0
                    while retry_count <= MAX_RETRIES:
                        try:
                            success = await process_task_from_queue(task_id, db)
                            if success:
                                break  # Task completed successfully
                            else:
                                # Task failed, will retry
                                retry_count += 1
                                if retry_count <= MAX_RETRIES:
                                    wait_time = 2 ** retry_count  # Exponential backoff
                                    logger.info(
                                        f"[Worker] Retrying task {task_id} "
                                        f"({retry_count}/{MAX_RETRIES}) after {wait_time}s"
                                    )
                                    await asyncio.sleep(wait_time)
                                else:
                                    logger.error(f"[Worker] Task {task_id} exceeded max retries")
                                    # Mark as FAILED_FINAL
                                    await task_service.update_task_status(
                                        db, uuid.UUID(task_id), "FAILED_FINAL",
                                        f"Failed after {MAX_RETRIES} retries"
                                    )
                        except Exception as e:
                            logger.error(f"[Worker] Error processing task {task_id}: {e}")
                            retry_count += 1
                            if retry_count <= MAX_RETRIES:
                                await asyncio.sleep(2 ** retry_count)

        except Exception as e:
            logger.error(f"[Worker] Unexpected error in worker loop: {e}")
            await asyncio.sleep(5)  # Wait before reconnecting


async def main():
    """Entry point for the worker process."""
    logger.info("[Worker] Starting AgentOps worker...")
    try:
        await worker_loop()
    except KeyboardInterrupt:
        logger.info("[Worker] Shutting down...")


if __name__ == "__main__":
    asyncio.run(main())
