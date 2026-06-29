from fastapi import FastAPI
from api.routes import tasks

app = FastAPI(
    title="AgentOps",
    description="Production-Ready Agent Execution Platform",
    version="0.1.0",
    # Swagger UI available at http://localhost:8000/docs
    # ReDoc available at http://localhost:8000/redoc
)

app.include_router(tasks.router)


@app.get("/health", tags=["system"])
async def health():
    """Health check — useful for Docker and load balancers to verify the service is up."""
    return {"status": "ok", "service": "agentops", "version": "0.1.0"}
