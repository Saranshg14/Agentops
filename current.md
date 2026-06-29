# Current Workspace State

This document captures the current ports, services, configurations, and documentation links for the **AgentOps** project.

## Active Ports & Service Mapping

| Service Name | Container Name | Host Port | Internal Port | Description |
| :--- | :--- | :--- | :--- | :--- |
| **API (FastAPI)** | `agentops-api-1` | `8000` | `8000` | FastAPI application server with hot-reload enabled. |
| **Database (PostgreSQL)** | `agentops-db-1` | `5432` | `5432` | Postgres database instance serving schema data. |

## Running Docker Containers

As of the last check, the following containers are up and running:

- **API Container**: `agentops-api-1` (Image: `agentops-api`)
  - Status: Up and Running
  - Network: Connected to default bridge network `agentops_default`
- **Database Container**: `agentops-db-1` (Image: `postgres:15`)
  - Status: Up and Healthy
  - Network: Connected to default bridge network `agentops_default`

## Conflicting Host Services (Stopped)

To free up port `5432` for the project's PostgreSQL container, the following conflicting container was stopped:
- **Container Name**: `onboarding-postgres`
- **Image**: `postgres:15`
- **Status**: Stopped

## Database Configuration

The PostgreSQL connection configuration is defined in the [docker-compose.yml](file:///c:/Users/saran/OneDrive/Desktop/Agentic%20ai%20project/Project/agentops/docker-compose.yml) file:

- **Database URL (Internal)**: `postgresql+asyncpg://postgres:postgres@db:5432/agentops`
- **Database URL (External/Host)**: `postgresql+asyncpg://postgres:postgres@localhost:5432/agentops`
- **Username**: `postgres`
- **Password**: `postgres`
- **Database Name**: `agentops`

## Documentation & API Endpoints

- **FastAPI Swagger UI Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **FastAPI ReDoc Docs**: [http://localhost:8000/redoc](http://localhost:8000/redoc)
- **Create Task Endpoint**: `POST http://localhost:8000/tasks` (accepts JSON payloads under `payload`)
- **List Tasks Endpoint**: `GET http://localhost:8000/tasks`
- **Get Task By ID Endpoint**: `GET http://localhost:8000/tasks/{task_id}`
