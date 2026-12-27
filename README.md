# Krikbuzz Live

A real-time, mobile-first cricket match centre with live ball-by-ball streaming, durable replay, over predictions, leaderboard, AI-moderated fan chat, AI ball commentary, and grounded **Ask the Match** Q&A.

## Architecture

Modular monolith with independent worker processes:

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router, Zustand, Lucide React
- **Backend API & WebSocket:** FastAPI, Pydantic v2, SQLAlchemy 2.x (async), Alembic, Uvicorn
- **Database:** PostgreSQL 16 (source of truth, transactional outbox, durable replay)
- **Pub/Sub & Rate Limiting:** Redis 7 (cross-instance fan-out + atomic Lua sliding-window rate limiter)
- **Workers:**
  - `app.workers.simulator` — lease-elected demo match simulator (generates a delivery every ~3s)
  - `app.workers.outbox_publisher` — publishes committed `outbox_events` to Redis Pub/Sub
  - `app.workers.ai_worker` — generates async ball commentary (Google Gemini or deterministic fallback)

## Quick Start (Docker Compose)

1. Copy environment template:
   ```bash
   cp .env.example .env
   ```
2. Optionally set `AI_API_KEY` (or `GEMINI_API_KEY`) for live Google Gemini commentary, moderation, and Ask the Match phrasing. The app runs fully without a key using deterministic fallbacks.
3. Start all services (PostgreSQL, Redis, migrations + seed, API, simulator, outbox publisher, AI worker, frontend):
   ```bash
   docker compose up --build
   ```
4. Open:
   - Frontend: http://localhost:5173
   - Backend API docs: http://localhost:8000/docs
   - Health check: http://localhost:8000/api/health

## Local Development (Without Docker for App Processes)

Start PostgreSQL and Redis:
```bash
docker compose up -d postgres redis
```

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

alembic upgrade head
python -m app.db.seed

# Terminal 1: API + WebSocket server
uvicorn app.main:app --reload --port 8000

# Terminal 2: Match simulator worker
python -m app.workers.simulator

# Terminal 3: Outbox publisher worker
python -m app.workers.outbox_publisher

# Terminal 4: AI commentary worker
python -m app.workers.ai_worker
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Single-Process Mode (Free-Tier Hosting)

For hosts that provide a single web service container (e.g., Render, Koyeb, Hugging Face Spaces), set:

```dotenv
RUN_EMBEDDED_WORKERS=true
```

This runs the simulator, outbox publisher, and AI commentary worker as managed `asyncio` tasks inside the FastAPI lifespan while still enforcing the `simulator_leases` database lock. Keep `RUN_EMBEDDED_WORKERS=false` (the default) when running separate worker containers via Docker Compose.

## Test Logins

No default production passwords are hardcoded in the repository.

- **Fan account (self-service):** Register any account at `/signup` or via `POST /api/auth/signup`. Public signup always creates a `fan` role (any client-supplied `role` is ignored).
  - Example local signup: `email: fan@example.com`, `password: StrongPassword123!`, `name: Demo Fan`
- **Admin account (trusted bootstrap):** Set `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD` in `.env`, then run `python -m app.db.seed` (or start with `RUN_EMBEDDED_WORKERS=true`). Admin access unlocks `POST /api/matches/{id}/simulate` (`pause`, `resume`, `status`).

## Feature Status

| Feature | Priority | Status | Notes |
| --- | --- | --- | --- |
| Live match list & scoreboard (`demo`) | P0 | Implemented & tested | Real-time updates via WS + REST snapshot |
| Cricket scoring engine | P0 | Implemented & tested | Legal balls, wides, no-balls, byes, leg-byes, wickets, strike rotation, innings transitions, CRR/RRR, reconstruction |
| Always-live simulator with DB lease | P0 | Implemented | Separate worker or embedded mode (`~3s` interval) |
| Transactional outbox + Redis Pub/Sub + WS replay | P0 | Implemented | Subscribe-before-HWM replay, gap repair, bounded client queues |
| Signup / Login (Argon2id + JWT + RBAC) | P0 | Implemented & tested | `fan` / `admin` enforced server-side |
| Over predictions (`0-5`, `6-10`, `11+`) & leaderboard | P0 | Implemented & tested | Atomic lock at over start, idempotent `10/3/0` settlement |
| Fan chat + rate limit (`5/10s`) + moderation | P0 | Implemented & tested | Redis Lua sliding window (`429`), deterministic + AI filter (`422`) |
| AI ball commentary + Ask the Match | P0 | Implemented & tested | Gemini adapter (`google-genai`) + deterministic fallbacks; allowlisted SQL intents |
| Mobile-first dark UI & accessibility | P0 | Implemented & built | Loading/empty/error/reconnecting states, Vitest passing |
| Multi-instance Redis Pub/Sub fan-out | P1 | Implemented | Enabled when `REDIS_URL` is reachable |
| Full Docker Compose E2E & 50-client WS load run | P1 | Script ready | [`backend/tests/load_test_ws.py`](backend/tests/load_test_ws.py) ready to run against live stack |
| Live Gemini API key verification | P1 | Fallback tested | Requires `AI_API_KEY` / `GEMINI_API_KEY` at runtime |
| Playwright E2E, innings summary, PWA, push, voice | P2 | Deferred | Out of scope for Release 1 |

## AI Usage Log

### Development-time AI assistance
- An AI coding assistant (Antigravity / Gemini) was used to reconcile the 12 specification documents in `docs/`, scaffold the FastAPI backend and React frontend, write the initial Alembic migration, implement the domain/service/worker modules, draft automated tests, and prepare documentation and CI configuration.
- All generated code was verified with automated checks (`pytest`: 38/38 passed, `ruff check`: 0 issues, `vitest`: 8/8 passed, `tsc -b && vite build`: passed).

### Runtime AI integration (Google Gemini)
- **Ball commentary (`app/workers/ai_worker.py`):** Generates a single short plain-text commentary line (`<= 180` chars) strictly from structured delivery facts outside the critical ball-commit path, with deterministic fallback when the API key is absent or provider calls fail/time out.
- **Chat moderation (`app/services/ai/provider.py`):** Runs a deterministic blocklist first, followed by Gemini safety classification when configured. Provider errors fail closed (`503`) by default so unmoderated abusive messages are never silently broadcast.
- **Ask the Match (`app/services/ask/service.py`):** Classifies questions into an allowlist of supported intents, runs parameterized SQL queries to fetch verified facts, refuses unsupported or prompt-injection queries, and optionally uses Gemini only to phrase the verified fact object.

## API Contract

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health` | Public | Returns `{"status": "ok"}` |
| `GET` | `/api/ready` | Public | Checks PostgreSQL and Redis connectivity |
| `POST` | `/api/auth/signup` | Public | Register fan account (`role` always `fan`) |
| `POST` | `/api/auth/login` | Public | Returns `{token, user}` |
| `GET` | `/api/auth/me` | Bearer | Current user profile |
| `GET` | `/api/matches` | Public | List matches including `demo` |
| `GET` | `/api/matches/{id}` | Public | Single match snapshot |
| `GET` | `/api/matches/{id}/balls?since=<seq>` | Public | Persisted deliveries with `seq > since` ascending |
| `WS` | `/ws?matchId=<id>&since=<seq>` | Public (Origin checked) | Replays missed balls then streams live events |
| `POST` | `/api/matches/{id}/predictions` | Bearer | Submit prediction (`0-5`, `6-10`, `11+`) before over starts |
| `GET` | `/api/matches/{id}/predictions/me` | Bearer | User's predictions and current open target over |
| `GET` | `/api/matches/{id}/leaderboard` | Public | Ranked users from persisted settled points |
| `GET` | `/api/matches/{id}/chat` | Public | Recent approved chat messages |
| `POST` | `/api/matches/{id}/chat` | Bearer | Send message (5/10s rate limit `429`, moderation `422`) |
| `POST` | `/api/matches/{id}/ask` | Public | Grounded Q&A from stored match data |
| `POST` | `/api/matches/{id}/simulate` | Admin | Pause / resume / status for simulator |

## Resolved Spec Decisions

- **JSON casing & over numbering:** Follows `docs/API_SPECIFICATION.md` and `docs/DATABASE_SCHEMA.md` canonically (`snake_case` fields, 1-based `over_number`). Every WebSocket ball event includes `type: "ball"` and integer `seq`.
- **Database table names:** Uses `docs/DATABASE_SCHEMA.md` (`users`, `matches`, `innings`, `balls`, `over_settlements`, `predictions`, `chat_messages`, `outbox_events`, `ball_commentaries`, `simulator_leases`).
- **Rate-limit ordering:** Enforced before AI moderation via an atomic Redis Lua rolling-window script (5 requests / 10s / user) with `429` + `Retry-After`.
- **AI env vars:** Supports `AI_API_KEY` / `AI_MODEL` with fallback lookup of `GEMINI_API_KEY` / `GEMINI_MODEL`.

## Testing

### Backend
```bash
cd backend
pytest -v
ruff check app tests
```

### Frontend
```bash
cd frontend
npm test
npm run build
```

### 50-Client WebSocket Load Test
With the stack running:
```bash
python backend/tests/load_test_ws.py --url ws://localhost:8000 --match demo --clients 50 --duration 20
```

## Environment Variables

See [`.env.example`](.env.example) for the complete list with safe placeholder defaults. Never commit `.env` or secrets to Git.
