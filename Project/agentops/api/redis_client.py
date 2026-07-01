import os
import redis.asyncio as redis

# Redis connection URL — same as Docker Compose service name
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

# Create a single Redis client instance — shared across the app
# decode_responses=True means strings stay as strings, not bytes
redis_client = redis.from_url(REDIS_URL, decode_responses=True)


async def get_redis():
    """FastAPI dependency to inject Redis client."""
    return redis_client
