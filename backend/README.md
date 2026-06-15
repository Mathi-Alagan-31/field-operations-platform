# Field Ops — Backend

FastAPI + PostgreSQL + Redis + Celery. Async API, Redis cache/pubsub, WebSocket
dashboard feed, Celery worker for async reports.

## Run with Docker (recommended)

```bash
cp .env.example .env                 # then edit JWT_SECRET
docker compose up --build            # db, redis, api, worker
# in another terminal — apply migrations + seed demo data:
docker compose exec api alembic upgrade head
docker compose exec api python -m scripts.seed
```

- API:        http://localhost:8000
- Swagger UI:  http://localhost:8000/docs
- Health:      http://localhost:8000/health

## Run locally without Docker (DB + Redis still needed)

```bash
# venv already at ./fastapi-env
fastapi-env/Scripts/activate          # Windows
pip install -r requirements.txt

# point .env at localhost (not the docker service names):
#   DATABASE_URL=postgresql+asyncpg://fieldops:fieldops@localhost:5432/fieldops
#   REDIS_URL=redis://localhost:6379/0

alembic upgrade head
python -m scripts.seed
uvicorn app.main:app --reload

# separate terminal — the Celery worker:
celery -A app.workers.celery_app.celery_app worker --loglevel=info -Q reports
```

## Demo credentials (after seeding)
`asha@fieldops.dev` / `password123`  (also ravi@, meera@)

## Smoke test the flow
```bash
# 1) login -> grab access_token
curl -s -X POST localhost:8000/auth/login \
  -d "username=asha@fieldops.dev&password=password123" | tee /tmp/login.json
TOKEN=$(python -c "import json;print(json.load(open('/tmp/login.json'))['access_token'])")

# 2) my tasks (Redis-cached)
curl -s localhost:8000/tasks -H "Authorization: Bearer $TOKEN"

# 3) send a location ping
curl -s -X POST localhost:8000/location -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"latitude":12.97,"longitude":77.59,"recorded_at":"2026-06-15T10:00:00Z","client_id":"demo-uuid-1"}'

# 4) request an async report -> poll it
curl -s -X POST localhost:8000/reports -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"type":"daily_activity"}'
curl -s localhost:8000/reports/1 -H "Authorization: Bearer $TOKEN"
```

## Tests
```bash
pytest                 # auth-core unit tests (no infra needed)
```

## Verify migrations match models
```bash
alembic revision --autogenerate -m "verify"   # should produce an EMPTY migration
```
