# Krikbuzz Live — Architecture

This document summarizes the system architecture, data model, event-delivery flow, and key engineering trade-offs. For full specifications, see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md), and [`docs/SYSTEM_DESIGN.md`](docs/SYSTEM_DESIGN.md).

## 1. High-Level System Diagram

```mermaid
flowchart TB
    Browser["React + Vite Client"]
    API["FastAPI API + WebSocket Server"]
    DB[("PostgreSQL (Source of Truth)")]
    Redis[("Redis (Pub/Sub + Rate Limits)")]
    Sim["Simulator Worker (Lease Leader)"]
    Outbox["Outbox Publisher Worker"]
    AIW["AI Commentary Worker"]
    Gemini["Google Gemini API (Provider Adapter)"]

    Browser <-->|"REST + WS /ws?matchId&since"| API
    API <--> DB
    API <--> Redis
    Sim -->|"Tx: seq + ball + innings + window + outbox"| DB
    DB --> Outbox
    Outbox -->|"Publish event envelope"| Redis
    Redis -->|"Fan-out to match rooms"| API
    DB --> AIW
    AIW --> Gemini
    AIW -->|"Persist ball_commentaries + outbox"| DB
```

### Deployment Modes
- **Multi-process (Docker Compose / production):** `api`, `simulator`, `outbox`, and `ai-worker` run as separate containers with `RUN_EMBEDDED_WORKERS=false`.
- **Single-process (free-tier hosting):** Setting `RUN_EMBEDDED_WORKERS=true` runs the simulator, outbox publisher, and AI commentary worker as managed `asyncio` tasks inside the FastAPI lifespan, still protected by the database `simulator_leases` table.

## 2. Data Model (PostgreSQL + Alembic)

All tables use UTC `TIMESTAMPTZ` columns, foreign keys, check constraints, and indexes managed via Alembic ([`backend/migrations/versions/0001_initial_schema.py`](backend/migrations/versions/0001_initial_schema.py)):

| Table | Purpose | Key Constraints |
| --- | --- | --- |
| `users` | Accounts and server-enforced roles (`fan`, `admin`) | `UNIQUE(email)`, Argon2id `password_hash`, `role IN ('fan', 'admin')` |
| `matches` | Match state, teams, target, active batters/bowler, `last_seq` | `id='demo'`, `last_seq >= 0`, `team_a <> team_b` |
| `innings` | Per-innings runs, wickets, legal balls, extras, status | `UNIQUE(match_id, innings_number)`, `wickets BETWEEN 0 AND 10` |
| `balls` | Every physical delivery (including wides/no-balls) | `UNIQUE(match_id, seq)`, `total_runs = runs_batter + extras` |
| `over_settlements` | Atomic over prediction lock & settlement state | `UNIQUE(match_id, innings_number, over_number)`, `status IN ('open','locked','settled')` |
| `predictions` | User over-run bucket predictions (`0-5`, `6-10`, `11+`) | `UNIQUE(user_id, match_id, innings_number, over_number)`, `points IN (0, 3, 10)` |
| `chat_messages` | Approved match chat messages | `body` 1–500 chars, indexed by `(match_id, created_at)` |
| `outbox_events` | Transactional outbox for reliable event publication | Partial/composite index on `(published_at, created_at)` |
| `ball_commentaries` | One persisted commentary record per ball | `UNIQUE(ball_id)`, `status IN ('generated','fallback','failed')` |
| `simulator_leases` | Leader election lease for match simulation | `match_id` PK, `lease_expires_at`, `is_paused` |

## 3. Event Delivery & Replay Flow

1. **Ball commit transaction:** In one PostgreSQL transaction, the simulator locks the match row, allocates `seq = last_seq + 1`, inserts into `balls`, updates `innings`/`matches`, locks `over_settlements` (`open -> locked` on first delivery of the over), settles completed overs (`10/3/0` points), and inserts an `outbox_events` row.
2. **Outbox fan-out:** The outbox publisher reads unpublished rows in sequence order and publishes them to Redis Pub/Sub (`krikbuzz:match:{match_id}`).
3. **WebSocket subscribe-before-HWM replay (`/ws?matchId=<id>&since=<seq>`):**
   - Registers the client connection and begins buffering live events **before** reading the committed high-water mark `H = match.last_seq`.
   - Replays committed deliveries where `seq > since AND seq <= H` from PostgreSQL in ascending order.
   - Drains buffered live events with `seq > H`, deduplicating by `seq`.
   - Uses a bounded per-client `asyncio.Queue` and dedicated sender task so a slow client cannot stall other fans.
4. **Client recovery:** `useMatchSocket` tracks `lastContiguousSeq`, deduplicates repeated deliveries, repairs sequence gaps via `GET /api/matches/{id}/balls?since=<seq>`, and reconnects with exponential backoff.

## 4. Key Trade-Offs

| Decision | Trade-Off & Rationale |
| --- | --- |
| **Modular monolith + workers (not microservices)** | Lower operational complexity and simpler local/free-tier hosting while keeping strict module boundaries (`api`, `domain`, `services`, `workers`). |
| **PostgreSQL as source of truth, Redis Pub/Sub for transport only** | Redis Pub/Sub is at-most-once and loses messages for disconnected subscribers; PostgreSQL guarantees durable history and exact replay. |
| **Transactional outbox** | Prevents publishing uncommitted balls or losing committed events on worker restart; consumers stay idempotent by `(match_id, seq)`. |
| **Async AI commentary outside scoring path** | Gemini latency or outages never delay ball persistence or live scoreboard updates; deterministic fallback commentary is always available. |
| **Allowlisted Ask the Match intents** | Parameterized SQL queries retrieve verified facts instead of letting an LLM generate arbitrary SQL or invent statistics. |
| **Rate limit before AI moderation** | Running the atomic rolling-window limiter (`5 / 10s`) before moderation protects AI quota from spam bursts. |
| **Single-process embedded workers option** | Enables free-tier single-container deployment while keeping multi-container Docker Compose as the default production layout. |
| **Public WS read with Origin check** | Matches the `/ws?matchId=<id>&since=<seq>` contract without putting long-lived bearer tokens in query URLs; write endpoints strictly require JWT Bearer auth. |
