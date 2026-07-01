# Phase 2: Redis Queue + Worker System

## The Goal

Transform the simple API from Phase 1 into a distributed system:
- API enqueues tasks to Redis
- Worker dequeues and processes them
- Both update the same Postgres database

**Why?** Because 100 concurrent API requests shouldn't block each other. With a queue, they all finish instantly. The worker processes them in parallel.

---

## The Mental Model

### Without a queue (what Phase 1 did):

```
POST /tasks (create)
    ↓ (blocks here while processing)
    Process task (takes 10 seconds)
    ↓
Return response

Result: If 100 requests arrive, they process sequentially.
100 requests × 10 seconds = 1000 seconds total = 16 minutes
```

### With a queue (what Phase 2 does):

```
POST /tasks (create)
    ↓
Enqueue to Redis (instant)
    ↓
Return response immediately (< 100ms)

Meanwhile, in parallel:
Worker 1 processes task #1
Worker 2 processes task #2
Worker 3 processes task #3
...

Result: 100 requests finish in < 1 second
Workers process them in parallel (10 tasks × 10 seconds / 10 workers = 10 seconds)
```

---

## The Technology: Redis + ARQ

### Redis

A key-value store with **lists**. Think of it like a safe queue:

```
Task arrives → lpush to "agentops:task:queue" (add to front)
Worker waiting → brpop from "agentops:task:queue" (remove from back)

List: [task3] ← [task2] ← [task1]
       (newest)           (oldest)
       Worker pops task1, processes it
       List: [task3] ← [task2]
```

**Why Redis instead of Postgres?**
- Redis is fast (in-memory, optimized for queues)
- Postgres is persistent (better for data that matters)
- Use both: Redis for queuing (speed), Postgres for audit trail (reliability)

### ARQ (Async Redis Queue)

A Python library that wraps Redis and handles:
- Job serialization (convert Python objects to JSON)
- Retry logic (automatic exponential backoff)
- Timeout handling (if a job takes too long)

**We're not using all of ARQ's features yet** — just using Redis directly for simplicity.

---

## The Code Flow

### When a task is created (API):

```python
@router.post("/tasks")
async def create_task(task_data, db, r):  # r = Redis client
    # Step 1: Save to Postgres
    task = await task_service.create_task(db, task_data)
    
    # Step 2: Enqueue to Redis
    await r.lpush("agentops:task:queue", str(task.id))
    
    # Step 3: Update status
    await task_service.update_task_status(db, task.id, "QUEUED")
    
    return task
```

At this point:
- Task is in Postgres with status=QUEUED
- Task ID is in Redis queue
- Response sent to client (< 100ms)

### When a worker dequeues (Worker):

```python
async def worker_loop():
    while True:
        # BRPOP: Block and wait for a task ID
        result = await r.brpop("agentops:task:queue", timeout=0)
        if result:
            queue_name, task_id = result
            
            # Process it
            await process_task_from_queue(task_id)
```

The worker:
1. Blocks on BRPOP (waits for something to appear in the queue)
2. When a task arrives, BRPOP returns immediately
3. Worker processes it
4. Worker updates status in Postgres
5. Loop continues

---

## Key Concepts You Need to Understand

### 1. Idempotency — The Silent Killer

**The problem:** If the worker crashes mid-processing, Redis will keep the task in the queue. When the worker restarts, it picks up the same task again.

Result: Task runs **twice**.

**The fix:** Idempotency key. Before running, check:
```python
if task.status in ["COMPLETED", "FAILED_FINAL"]:
    # Already processed, skip
    return True
```

This way, even if it dequeues twice, it only processes once.

### 2. Exponential Backoff — Smart Retries

When an API call fails (Clearbit times out), don't retry immediately. Wait longer each time:

```
Attempt 1: Fail
Wait 2^1 = 2 seconds
Attempt 2: Fail
Wait 2^2 = 4 seconds
Attempt 3: Fail
Wait 2^3 = 8 seconds
Attempt 4: Success ✓
```

Why? Because the API might be temporarily down. Hammering it immediately makes things worse. Gradual backoff gives it time to recover.

### 3. Dead-Letter Queue — The Timeout Bin

If a task fails after MAX_RETRIES, mark it as FAILED_FINAL and move it to a dead-letter queue for manual inspection.

```python
if retry_count > MAX_RETRIES:
    await task_service.update_task_status(
        db, task_id, "FAILED_FINAL",
        "Failed after 3 retries"
    )
    # In Phase 4, we'd enqueue to a separate "dead_letter_queue"
```

---

## Docker Compose Changes

Phase 1 had: API + Postgres
Phase 2 adds: Redis + Worker

```yaml
services:
  api:           # FastAPI (creates tasks, enqueues)
  db:            # PostgreSQL (stores state)
  redis:         # Redis (queue storage)
  worker:        # Worker process (dequeues, processes)
```

The worker runs in its **own container**. It:
- Connects to same Redis
- Connects to same Postgres
- Runs in a loop, listening for jobs

---

## Running Phase 2

### Step 1: Start everything

```bash
docker compose up --build
```

You should see:
```
api_1     | Uvicorn running on 0.0.0.0:8000
db_1      | database system is ready to accept connections
redis_1   | Redis is ready to accept connections
worker_1  | [Worker] Connected to Redis
worker_1  | [Worker] Listening to queue: agentops:task:queue
```

### Step 2: Create a task

```bash
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"payload": {"name": "John", "email": "john@acme.com", "company": "Acme"}}'
```

You should see in the logs:
```
api       | Task created with ID: abc-123
api       | Task enqueued to Redis
worker    | [Worker] Dequeued task: abc-123
worker    | [Agent] Enriching lead: John from Acme
worker    | [Agent] Scoring lead: John
worker    | [Agent] Drafting email to John
worker    | [Worker] Task abc-123 status → COMPLETED ✓
```

### Step 3: Check the database

```bash
curl http://localhost:8000/tasks/abc-123
```

Response should show:
```json
{
  "id": "abc-123",
  "status": "COMPLETED",
  "payload": {"name": "John", ...},
  "retry_count": 0,
  "error_message": null,
  "created_at": "2024-05-15T10:30:00Z",
  "updated_at": "2024-05-15T10:30:05Z"
}
```

### Step 4: Test concurrent tasks

```bash
# Create 5 tasks rapidly
for i in {1..5}; do
  curl -X POST http://localhost:8000/tasks \
    -H "Content-Type: application/json" \
    -d "{\"payload\": {\"name\": \"Lead $i\"}}" &
done
wait

# Watch the worker process all 5 in parallel
# Check status
curl http://localhost:8000/tasks?status=COMPLETED
```

All 5 should complete in ~10 seconds (one at a time, sequentially). In Phase 4 when we add multiple workers, they'd run in parallel.

---

## What to Understand (Not Just Build)

### 1. Why Redis list and not a database table?

Redis is optimized for:
- Fast push/pop (microseconds)
- Blocking operations (wait for data)
- In-memory (no disk I/O)

Postgres is optimized for:
- Complex queries
- ACID transactions
- Persistent storage

Use the right tool for each job.

### 2. Why BRPOP blocks instead of polling?

**Polling (bad):**
```python
while True:
    task = await r.get("next_task")  # Check every 100ms
    if task:
        process(task)
    else:
        await asyncio.sleep(0.1)  # Waste CPU
```

**Blocking (good):**
```python
while True:
    task = await r.brpop("queue")  # Sleeps until something arrives
    process(task)  # CPU wakes up only when needed
```

BRPOP is **lazy** — it doesn't waste CPU checking an empty queue.

### 3. Why separate container for the worker?

Because:
- The API needs to respond fast (short requests)
- The worker processes long jobs (30 seconds for one task)
- If they shared a container, long jobs would block the API

Two containers = two independent processes = both can do their thing.

---

## Testing Failure Cases

### Test 1: What happens if the worker crashes?

```bash
# Terminal 1: Start everything
docker compose up

# Terminal 2: Create a task
curl -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d '{"payload": {"name": "Test"}}'

# Terminal 3: Kill the worker
docker compose kill worker

# Watch: Task goes to status=RUNNING but never completes

# Restart the worker
docker compose up -d worker

# Watch: Worker resumes from where it left off (or retries)
```

### Test 2: What if Redis goes down?

```bash
docker compose stop redis

# API requests will still work (task saved to Postgres)
# But they won't be queued

docker compose start redis

# Now they get queued
```

This is a **trade-off**: Reliability vs. consistency. In Phase 4, we'll add alerting for this.

---

## Exercises

1. **Add a second worker container** in docker-compose.yml and watch both process tasks in parallel

2. **Simulate a task failure** by adding a deliberate error in `simulate_agent_work()`, then watch retry logic kick in

3. **Query the database** to find all tasks that failed:
   ```bash
   docker compose exec db psql -U postgres -d agentops -c "SELECT id, status, error_message FROM tasks WHERE status = 'FAILED';"
   ```

4. **Test idempotency** by manually enqueueing the same task ID twice and confirming it only processes once

---

## The Mental Shift

Phase 1: "The API does everything"
Phase 2: "The API enqueues, the worker executes"

This is the foundation for scaling. In Phase 3, we replace `simulate_agent_work()` with real LangGraph. In Phase 4, we add monitoring so you can see what's failing and why.

But the queue architecture? That stays. It's the backbone.
