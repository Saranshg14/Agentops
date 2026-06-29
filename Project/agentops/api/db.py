import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

# asyncpg is the async postgres driver — this URL format is required
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/agentops"
)

# echo=True prints every SQL query to the console — great for learning, turn off in prod
engine = create_async_engine(DATABASE_URL, echo=True)

# Session factory — creates a new session for each request
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

# All your models inherit from this Base — it's how SQLAlchemy knows about your tables
class Base(DeclarativeBase):
    pass

# FastAPI dependency — injects a DB session into any route that needs one
# The session automatically closes when the request is done
async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
