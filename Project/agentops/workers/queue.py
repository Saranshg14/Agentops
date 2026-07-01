import os
from arq import create_pool
from arq.connections import RedisSettings

# ARQ needs to know where Redis is
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# This is what ARQ uses to connect to Redis
redis_settings = RedisSettings(host="redis", port=6379, database=0)


async def create_job_pool():
    """Create a connection pool to Redis for job processing."""
    return await create_pool(redis_settings)
