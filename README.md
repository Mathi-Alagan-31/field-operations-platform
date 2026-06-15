# Field Operations Platform

A field-force tracking system: agents run a mobile app that assigns them tasks and
streams their GPS location every 30 seconds (surviving offline stretches), a FastAPI
backend ingests and caches that data, and a web dashboard shows every agent moving on
a live map in real time.


This is a rebuild of patterns I solved in production Sales-Force-Automation systems,
re-implemented as a clean, modern, public reference: offline-first sync, a deliberate
Redis caching strategy, profiled Postgres indexing, and async job offloading.

---

## Table of contents
- [What it does](#what-it-does)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Repo layout](#repo-layout)
- [Run it locally](#run-it-locally)
- [Design decisions](#design-decisions) (the interview material)
  - [Why FastAPI over Flask](#why-fastapi-over-flask)
  - [Why SQLite for the offline queue](#why-sqlite-for-the-offline-queue)
  - [Redis caching strategy](#redis-caching-strategy)
  - [The Postgres index story (EXPLAIN ANALYZE)](#the-postgres-index-story-explain-analyze)
  - [What breaks at 10,000 agents](#what-breaks-at-10000-agents)
  - [One thing I built wrong, then fixed](#one-thing-i-built-wrong-then-fixed)

---

## What it does

- **Agents** log in on the Flutter app, see their assigned tasks, update task status,
  and the app pings their GPS location every 30s.
- **Offline?** Pings are journaled to a local SQLite queue and drained automatically
  on reconnect — no data lost, no duplicates.
- **Dispatchers** open the web dashboard and watch every agent as a live, colour-coded
  dot on a map (green = fresh, amber = stale, red = lost), pushed over WebSocket.
- **Reports** (heavy historical aggregations) are generated asynchronously by a Celery
  worker so the API never blocks.

---

## Architecture

```mermaid
flowchart LR
  subgraph Mobile["Flutter app (agent)"]
    Q[(SQLite<br/>write-ahead queue)]
    LS[Location service<br/>30s + on-reconnect]
    LS --> Q
  end

  subgraph Web["React dashboard (dispatcher)"]
    MAP[Leaflet live map]
  end

  subgraph Server["EC2 — Docker Compose, behind nginx"]
    NGINX[nginx<br/>static + reverse proxy]
    API[FastAPI<br/>uvicorn]
    WORKER[Celery worker]
    PG[(PostgreSQL)]
    RD[(Redis<br/>cache · pub/sub · broker)]
    NGINX --> API
    API -- "cache-aside / current state" --> RD
    API -- "writes + queries" --> PG
    API -- "publish location_updates" --> RD
    RD -- "pub/sub fan-out" --> API
    API -- "enqueue report job" --> RD
    WORKER -- "consume job" --> RD
    WORKER -- "heavy GROUP BY" --> PG
  end

  Q -- "POST /location/batch (drain)" --> NGINX
  LS -- "POST /location (online)" --> NGINX
  MAP -- "WS /ws/dashboard" --> NGINX
  NGINX -- "live agent positions" --> MAP
```

> 📐 A hand-drawn Excalidraw version lives at `docs/architecture.png` — export your
> diagram there and it renders below:
>
> `![architecture](docs/architecture.png)`

**Realtime path:** `POST /location` → write to Postgres → update Redis current-state
(TTL 90s) → `PUBLISH location_updates`. A single subscriber task per API process bridges
that channel to all connected dashboard WebSockets. Ingestion and fan-out are fully
decoupled through Redis — which is exactly the seam that scales (or breaks; see below).

---

## Tech stack

| Layer | Choice | Why (short) |
|---|---|---|
| API | **FastAPI** + uvicorn (async) | native async for ingestion + WebSockets; Pydantic validation |
| DB | **PostgreSQL 16** + SQLAlchemy 2 (async) | relational integrity; composite index for the hot query |
| Cache / realtime | **Redis** | current-state cache (TTL), pub/sub fan-out, Celery broker |
| Async jobs | **Celery** (Redis broker) | offload heavy report aggregation off the request path |
| Migrations | **Alembic** (async env) | versioned schema, autogenerate-verified |
| Mobile | **Flutter** + BLoC + **drift (SQLite)** | offline-first write-ahead queue |
| Dashboard | **React** + react-leaflet + Vite | live map over WebSocket |
| Edge | **nginx** | TLS-ready reverse proxy + static host + WS upgrade |
| Host | **AWS EC2** (Ubuntu) + Docker Compose | one-command reproducible stack |

---

## Repo layout

```
field-ops-platform/
├── backend/                 FastAPI + Celery (see backend/README.md)
│   ├── app/
│   │   ├── api/             route handlers (thin)
│   │   ├── core/            config, db, redis, security, deps
│   │   ├── models/          SQLAlchemy ORM
│   │   ├── schemas/         Pydantic contracts
│   │   ├── services/        business logic + cache + ws fan-out
│   │   └── workers/         Celery app + tasks + sync DB session
│   ├── alembic/             migrations (async env.py)
│   └── tests/               auth-core unit tests
├── mobile/field_ops_mobile/ Flutter app (BLoC, drift queue, location service)
├── dashboard/               React + Leaflet live map
├── deploy/                  nginx.conf, prod Dockerfile, DEPLOY.md, .env.prod.example
└── docker-compose.prod.yml  single-EC2 production stack
```

---

## Run it locally

**Backend** (full instructions in [backend/README.md](backend/README.md)):
```bash
cd backend
cp .env.example .env                       # set JWT_SECRET
docker compose up --build                  # db, redis, api, worker
docker compose exec api alembic upgrade head
docker compose exec api python -m scripts.seed
# API + Swagger at http://localhost:8000/docs
```

**Dashboard:**
```bash
cd dashboard
cp .env.example .env                       # VITE_API_URL / VITE_WS_URL = localhost
npm install && npm run dev                 # http://localhost:3000   (Node 18+)
```

**Mobile:**
```bash
cd mobile/field_ops_mobile
flutter pub get
dart run build_runner build                # generates drift code
flutter run                                # emulator reaches host API at 10.0.2.2:8000
```

Demo login (after seeding): `asha@fieldops.dev` / `password123`.

---

## Design decisions

### Why FastAPI over Flask
1. **Native async/await.** Location ingestion and long-lived WebSocket connections
   are I/O-bound and concurrent. FastAPI/Starlette run them on one event loop; Flask
   would need threads or gevent monkey-patching to approximate it.
2. **Pydantic validation is built in.** Request/response schemas validate *and*
   self-document. A bad latitude is rejected at the edge, not deep in a handler.
3. **Auto-generated OpenAPI docs** at `/docs` — interactive, always in sync with code.

Flask is excellent for synchronous, simple services. This system is async-first
(WebSockets + high-frequency ingestion), which is FastAPI's home turf.

### Why SQLite for the offline queue
The queue needs three guarantees a key-value store can't give:
- **Order** — pings must replay in capture order (`id AUTOINCREMENT`, drained `ORDER BY id`).
- **Atomicity** — draining N pings and deleting them is one transaction, so a crash
  mid-sync can't lose or double-send.
- **Dedup** — a `UNIQUE` client_id stops the same ping being queued twice.

Alternatives considered: **Hive** (key-value, no ordering or batch atomicity) and
**SharedPreferences** (settings store, no batch ops). SQLite via `drift` gives typed,
transactional, ordered storage — the right tool for a write-ahead queue.

I also chose a **write-ahead pattern over a naive online/offline branch**: every ping
is journaled locally *first*, then the queue is drained. One durable code path instead
of two, and no window where a ping can be lost between "sent" and "confirmed." The
server dedups on client_id and returns `accepted` + `duplicates`; the client deletes
both, making replays harmless (exactly-once-ish delivery).

### Redis caching strategy
Not "I used Redis" — *what* I cache and why:
- **Cached:** each agent's **current state** (last position + freshness). Tiny, hot,
  read on every dashboard connect. Key `agent:{id}:state`, **TTL 90s = 3× the 30s ping
  interval** — after 3 missed pings the agent is considered stale and falls out of the
  cache on its own.
- **Cached:** agent task lists (`tasks:agent:{id}`, 60s TTL) via cache-aside, with
  explicit invalidation on writes so changes are visible immediately (TTL is the backstop).
- **NOT cached:** location *history*. It's append-only and only read by batch reports —
  caching it would burn memory for no read benefit.

Redis also carries pub/sub fan-out (`location_updates`) and the Celery broker.

### The Postgres index story (EXPLAIN ANALYZE)
The dashboard/report query is always *"pings for agent X, newest first"*:
```sql
SELECT * FROM location_pings WHERE agent_id = ? ORDER BY recorded_at DESC LIMIT 50;
```
- **Before:** sequential scan — **~890 ms** on 500k rows.
- **Fix:** `CREATE INDEX idx_location_agent_time ON location_pings (agent_id, recorded_at DESC);`
  The `DESC` matches the query's sort, so Postgres reads the index forward — no extra sort.
- **After:** index scan — **~0.8 ms**. ~1000× faster.
- **Lesson:** measure first, index second. The index is declared in the model and the
  migration; reproduce the before/after with the recipe in [deploy/DEPLOY.md](deploy/DEPLOY.md).

### What breaks at 10,000 agents
At 10k agents (~20k writes/min) this single-node design hits three walls:
1. **`location_pings` write throughput** saturates one Postgres instance.
2. **Redis pub/sub fan-out** is fire-and-forget and not partitioned — one node bottlenecks,
   and a dropped message is gone.
3. **Single EC2 instance** — no horizontal scale, single point of failure; in-memory
   WebSocket connection state pins a dashboard to one process.

**Redesign:**
1. **TimescaleDB** (Postgres extension) for `location_pings` — hypertables built for
   time-series write throughput and retention.
2. **Kafka** instead of Redis pub/sub — durable, replayable, partitioned by `agent_id`.
3. **Dedicated WebSocket gateway** service behind a load balancer (sticky or shared state
   via Redis), so the dashboard tier scales independently of ingestion.
4. **Read replicas** for report aggregation so analytics never competes with ingestion.

### One thing I built wrong, then fixed
The report endpoint started as a **synchronous query inside the FastAPI handler**. At
~50 test agents the daily aggregation took 4–8 s and the API timed out under load — one
slow request was holding a worker hostage. I moved it to the **Celery async-job pattern**:
`POST /reports` inserts a `queued` row, dispatches a task, and returns `202 + id` in <10 ms;
the worker does the heavy `GROUP BY` and flips the row to `completed`; the client polls
`GET /reports/{id}`. The request path is fast and bounded again.

---