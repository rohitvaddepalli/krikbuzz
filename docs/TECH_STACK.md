# Krikbuzz Live — Technology Stack

**Version:** 1.0  
**Status:** Recommended implementation baseline  
**Architecture:** React SPA + FastAPI modular monolith + PostgreSQL + Redis + background workers

## 1. Stack at a glance

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend language | TypeScript | Type-safe UI and API contracts |
| Frontend framework | React | Component-based live match interface |
| Build tooling | Vite | Local development and production bundling |
| Styling | Tailwind CSS | Responsive design system and utility styling |
| UI primitives | shadcn/ui + Radix UI | Accessible dialogs, tabs, menus and form controls |
| Icons | Lucide React | Consistent interface icons |
| Routing | React Router | Client-side page and route management |
| Server state | TanStack Query | API fetching, caching, retries and invalidation |
| Small client state | Zustand or React Context | UI-only state such as selected tab and preferences |
| Charts | Recharts (optional) | Run-rate and match trend visualisations |
| Backend language | Python | API, domain logic and background jobs |
| API framework | FastAPI | REST endpoints and WebSocket endpoint |
| Validation | Pydantic | Request, response and event validation |
| ORM | SQLAlchemy 2.x | Database models and queries |
| Migrations | Alembic | Versioned database schema changes |
| ASGI server | Uvicorn | Runs the FastAPI application |
| Primary database | PostgreSQL | Durable users, matches, deliveries, predictions and chat |
| Cache / pub-sub / rate limits | Redis | Cross-instance event fan-out and fast counters |
| Authentication | JWT access tokens + Argon2id password hashing | Authenticated API access and secure password storage |
| AI provider | Google Gemini through an adapter interface | Commentary, Ask the Match and moderation assistance |
| Background processing | Separate Python worker processes | Simulator, outbox publisher, AI jobs and settlement |
| Backend tests | Pytest + HTTPX | Unit, API and integration tests |
| Frontend tests | Vitest + React Testing Library | Component and UI behavior tests |
| End-to-end tests | Playwright | Critical user journeys and responsive checks |
| Code quality | Ruff + ESLint + Prettier | Formatting and static checks |
| Containers | Docker + Docker Compose | Reproducible local environment |
| CI | GitHub Actions | Automated lint, tests and build checks |

## 2. Frontend

### Required dependencies

- `react`, `react-dom`
- `typescript`
- `vite`
- `react-router-dom`
- `tailwindcss`
- `@tanstack/react-query`
- `zustand` (optional; use only for cross-page client UI state)
- `lucide-react`
- `zod` (optional, for validating client-side forms and payloads)
- `recharts` (optional, only if a chart is actually required)

### Frontend responsibilities

1. Render the live match centre and all responsive layouts.
2. Fetch match metadata and initial ball history through REST.
3. Open the WebSocket connection and resume from the last contiguous sequence.
4. Deduplicate events and recover sequence gaps through the REST history endpoint.
5. Display predictions, leaderboard, chat and Ask the Match.
6. Represent loading, disconnected, stale, empty and error states clearly.
7. Keep authoritative cricket scoring and permissions on the server.

Use TanStack Query for server-owned data. Do not mirror the complete API cache into Zustand. Keep local component state local unless multiple distant components genuinely need it.

## 3. Backend

### Required Python packages

| Package | Use |
|---|---|
| `fastapi` | HTTP routes and WebSocket handling |
| `uvicorn[standard]` | ASGI server |
| `pydantic` / `pydantic-settings` | Validation and environment configuration |
| `sqlalchemy[asyncio]` | ORM and database access |
| `asyncpg` | Async PostgreSQL driver |
| `alembic` | Database migrations |
| `redis` | Redis client |
| `PyJWT` or `python-jose` | JWT signing and verification; choose one |
| `pwdlib[argon2]` or a maintained Argon2 library | Password hashing |
| `httpx` | Async HTTP calls to the AI provider |
| `google-genai` | Gemini API integration |
| `pytest`, `pytest-asyncio`, `httpx` | Automated tests |
| `ruff` | Python linting and formatting |

Pin compatible dependency versions in a lock file. Do not install multiple libraries that solve the same problem without a clear reason.

### Backend responsibilities

- Validate every incoming request with Pydantic.
- Keep route handlers thin; put cricket and prediction rules in domain services.
- Persist each delivery and update match state in one database transaction.
- Publish committed events through a transactional outbox.
- Support WebSocket replay and ordered live delivery.
- Enforce roles, prediction windows and chat rate limits on the server.
- Run the simulator and AI tasks as separate worker processes, not as duplicate startup tasks in every API instance.

## 4. Data and messaging

### PostgreSQL — source of truth

Use PostgreSQL for:
- users and roles;
- matches and innings state;
- sequenced ball deliveries;
- predictions and settlement results;
- chat messages and moderation outcomes;
- AI commentary and summaries, where retained;
- transactional outbox events.

Use constraints and unique indexes to enforce invariants such as one prediction per user per target over and one delivery sequence per match.

### Redis — acceleration and fan-out

Use Redis for:
- Pub/Sub fan-out between multiple API instances;
- rolling-window chat rate limits;
- optional short-lived match snapshots or leaderboard caches.

Redis Pub/Sub is not a durable event store. A disconnected subscriber can miss messages. Always recover missed ball events from PostgreSQL using `since=<seq>`. Consider Redis Streams only if durable broker-side consumption becomes necessary.

## 5. AI integration

Use a provider interface such as:

```python
class LLMProvider:
    async def generate_commentary(self, ball_context: dict) -> str: ...
    async def answer_match_question(self, question: str, match_context: dict) -> str: ...
    async def moderate_chat(self, text: str) -> dict: ...
```

Implement the Gemini adapter first. Keep the provider, model identifier, API key and timeout settings in environment configuration. The rest of the application should depend on the interface, not on Gemini-specific SDK types.

AI must not be in the critical ball persistence or WebSocket delivery path. A provider timeout must not stop the simulator or scoreboard. Ask the Match must answer only from retrieved match facts and explicitly say when the stored data does not contain the answer.

## 6. Local development environment

Recommended local services:

```text
React + Vite frontend       http://localhost:5173
FastAPI backend             http://localhost:8000
FastAPI OpenAPI docs        http://localhost:8000/docs
PostgreSQL                  localhost:5432
Redis                       localhost:6379
```

Use Docker Compose for PostgreSQL and Redis. Running the frontend and Python processes directly on the host is also acceptable during early development.

Example repository environment files:

```text
.env.example
frontend/.env.example
backend/.env.example
```

Never commit `.env` files, API keys, database passwords or JWT secrets.

## 7. Environment variables

```dotenv
APP_ENV=development
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/krikbuzz
REDIS_URL=redis://localhost:6379/0
JWT_SECRET_KEY=replace-with-a-long-random-secret
JWT_ACCESS_TOKEN_MINUTES=30
AI_PROVIDER=gemini
GEMINI_API_KEY=
GEMINI_MODEL=
CORS_ORIGINS=http://localhost:5173
```

These are illustrative development values. Use strong secrets and managed configuration in deployed environments. Keep variable names consistent with the implementation's settings module.

## 8. Deployment approach

For the assignment, deploy the frontend and backend as separate services, with managed PostgreSQL and Redis where available. Confirm that the selected host supports persistent WebSocket connections and background worker processes before choosing it.

Minimum deployment requirements:
- HTTPS and WSS;
- production environment variables and secret management;
- database migrations as a controlled release step;
- health checks;
- structured logs;
- one active simulator leader for the `demo` match;
- worker monitoring and restart policy;
- CORS and WebSocket origin restrictions.

## 9. Scope control: what not to add initially

Do not introduce Kubernetes, Kafka, microservices, a vector database, a complex state-management framework or a multi-agent orchestration framework for this assignment. They add operational cost without helping satisfy the required evaluation criteria.

Start with a modular monolith, PostgreSQL, Redis Pub/Sub, one simulator worker and one AI worker. Extract components only when a measured need appears.

## 10. Official documentation

- [React](https://react.dev/)
- [Vite](https://vite.dev/guide/)
- [Tailwind CSS](https://tailwindcss.com/docs)
- [shadcn/ui](https://ui.shadcn.com/docs)
- [React Router](https://reactrouter.com/)
- [TanStack Query](https://tanstack.com/query/latest/docs/framework/react/overview)
- [FastAPI](https://fastapi.tiangolo.com/)
- [FastAPI WebSockets](https://fastapi.tiangolo.com/advanced/websockets/)
- [Pydantic](https://docs.pydantic.dev/latest/)
- [SQLAlchemy](https://docs.sqlalchemy.org/en/20/)
- [Alembic](https://alembic.sqlalchemy.org/en/latest/)
- [PostgreSQL](https://www.postgresql.org/docs/current/)
- [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/)
- [Google Gemini API](https://ai.google.dev/gemini-api/docs)
- [Pytest](https://docs.pytest.org/)
- [Playwright](https://playwright.dev/docs/intro)
