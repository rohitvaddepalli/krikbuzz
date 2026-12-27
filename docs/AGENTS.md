# AGENTS.md — Krikbuzz Live Engineering Instructions

This file defines working rules for AI coding agents and human contributors. Read this before changing code.

## 1. Project mission

Build Krikbuzz Live: a mobile-first real-time cricket match centre with a continuously simulated `demo` match, durable ball history, WebSocket fan-out and replay, predictions, leaderboard, moderated chat and grounded AI.

The evaluator's API contract is mandatory. Do not rename routes, query parameters, required request fields or required response fields.

## 2. Source-of-truth documents

Before implementation, read:
1. `PRD.md`
2. `ARCHITECTURE.md`
3. `DATABASE_SCHEMA.md`
4. `API_SPECIFICATION.md`
5. `SYSTEM_DESIGN.md`
6. `AI_DESIGN.md`
7. `DEVELOPMENT_PLAN.md`
8. `TESTING_PLAN.md`
9. `FEATURES.md`

If code and docs disagree, do not silently choose. Identify the discrepancy, explain it and update the relevant document with the implementation decision.

## 3. Required technology choices

- Frontend: React (Vite recommended).
- Backend: Python FastAPI.
- Database: PostgreSQL.
- ORM: SQLAlchemy 2.x.
- Migrations: Alembic.
- Cross-instance messaging/rate limits: Redis.
- WebSocket: FastAPI/Starlette native WebSocket support.
- AI provider: configurable adapter; Gemini is the initial provider.
- Containers: Docker Compose for local development.

Do not introduce additional infrastructure without explaining the benefit and operational cost.

## 4. Non-negotiable engineering invariants

### Ball data
- PostgreSQL is authoritative.
- Every delivery, including wide/no-ball, receives a per-match increasing integer sequence.
- Persist ball, update score and insert outbox event in one transaction.
- Never broadcast an uncommitted ball.
- Sequence allocation must be safe under concurrent worker attempts.
- Simulator must be independent of browser connections and API worker startup.
- Only one simulator leader may generate the same match at a time.

### WebSocket
- Required endpoint: `/ws?matchId=<id>&since=<seq>`.
- Every ball message has `"type": "ball"` and integer `"seq"`.
- Replay all `seq > since` in ascending order before later live events.
- Subscribe to live events before capturing replay high-water mark.
- Use a per-connection ordered sender and bounded queue.
- Detect gaps; never silently skip them.
- Treat transport as at-least-once/duplicate-capable; deduplicate by match and sequence.
- Redis Pub/Sub is not the durable replay store.

### Cricket scoring
- Overs count legal balls only.
- Every physical delivery has its own sequence.
- Extras are represented separately from batter runs.
- Total runs equal batter runs plus extras.
- Wicket semantics are explicit and tested.
- Never derive overs by dividing number of ball rows by six.

### Predictions
- Valid buckets only: `0-5`, `6-10`, `11+`.
- One prediction per user/match/innings/over.
- Backend enforces lock before first delivery of target over.
- Use database uniqueness and transaction locking.
- Settlement is idempotent.
- Points: correct 10, adjacent 3, otherwise 0.

### Chat
- Maximum five accepted messages per user in a rolling ten-second window.
- Apply rate limit server-side and share state across instances.
- Moderate before persistence and broadcast.
- Abusive content returns HTTP 422.
- Never render user content as trusted HTML.

### AI
- AI commentary must not block the ball feed.
- Generate commentary once per ball, not once per fan.
- Ask the Match uses allowlisted intents and parameterized repository queries.
- Never execute arbitrary LLM-generated SQL.
- Unsupported questions must be refused.
- Model output is untrusted and must be validated.
- Provider outage must not stop scoring or ball delivery.

### Security
- Public signup always creates `fan`.
- Admin role is provisioned through trusted server-side process.
- Passwords are adaptively hashed; never stored in plaintext.
- Secrets live in environment/secret manager, never source control.
- Do not log passwords, access tokens or provider API keys.
- Enforce authorization on the server, not just in UI.

## 5. Required API contract

Do not change:
- `GET /api/health` → `{ "status": "ok" }`
- `POST /api/auth/signup` `{email,password,name}` → `{token,user}`
- `POST /api/auth/login` `{email,password}` → `{token,user}`
- `GET /api/matches`
- `GET /api/matches/:id/balls?since=<seq>` → `{balls:[...]}`
- `/ws?matchId=<id>&since=<seq>`
- `POST /api/matches/:id/predictions` `{innings,over,bucket}`
- `GET /api/matches/:id/leaderboard`
- `POST /api/matches/:id/chat` `{text}`
- `POST /api/matches/:id/ask` `{question}` → `{answer}`
- `POST /api/matches/:id/simulate` (admin only)

Additive fields are allowed if backward compatible.

## 6. Repository conventions

Recommended backend modules:
- `api/`: HTTP routes only.
- `core/`: config, security and dependencies.
- `models/`: SQLAlchemy models.
- `schemas/`: Pydantic request/response models.
- `repositories/`: database queries.
- `domain/`: pure scoring and prediction rules.
- `services/`: orchestration.
- `websocket/`: connection management and replay.
- `events/`: outbox and event envelopes.
- `simulator/`: independent simulator worker.
- `ai/`: provider adapter, commentary, moderation and Q&A.
- `tests/`: unit, integration and contract tests.

Recommended frontend modules:
- `features/auth`
- `features/matches`
- `features/live-feed`
- `features/predictions`
- `features/leaderboard`
- `features/chat`
- `features/ask-match`
- `shared/api`
- `shared/websocket`
- `shared/ui`

Use descriptive names and small functions. Avoid giant route files and giant React components.

## 7. Coding workflow

For every task:
1. Read the relevant source documents and existing code.
2. State the intended files and behavior before broad changes.
3. Implement the smallest coherent increment.
4. Add or update tests in the same change.
5. Run targeted tests.
6. Run full relevant test suite.
7. Report commands run and actual results.
8. Update documentation when contracts or decisions change.

Do not claim tests pass unless they were executed and passed.

## 8. Database rules

- Use Alembic migrations for schema changes.
- Do not rely on automatic table creation in production.
- Add constraints for uniqueness and valid enum-like values.
- Use UTC timestamps.
- Use parameterized SQL/ORM.
- Keep transactions short.
- Add indexes for replay and common leaderboard queries.
- Avoid N+1 queries.
- Do not delete durable ball history to fix a replay bug.

## 9. Frontend rules

- Do not hardcode live score or leaderboard data in production components.
- Fetch initial state before/while connecting WebSocket.
- Maintain `last_contiguous_seq`.
- Deduplicate repeated ball events.
- Detect sequence gaps and repair.
- Show connection state and stale-data state.
- Provide loading, empty and error states.
- Use semantic HTML and keyboard-accessible controls.
- Never assume client-side prediction lock is authoritative.

## 10. AI rules

- Keep prompts versioned in code.
- Keep provider-specific SDK calls inside adapter.
- Add timeout and bounded concurrency.
- Validate all output.
- Use deterministic fallback commentary.
- Ask-the-match must map intents to reviewed query functions.
- Record enough metadata for debugging without storing unnecessary personal information.
- Do not send credentials or full user profiles to the model.

## 11. Testing rules

At minimum, tests must cover:
- score calculations and extras,
- sequence allocation and transaction rollback,
- replay and reconnect race,
- duplicate and out-of-order events,
- 50-client fan-out target,
- prediction lock race and idempotent settlement,
- rate limit across instances,
- HTTP 422 moderation rejection,
- AI provider outage and fallback,
- grounded answer and unsupported refusal,
- fan/admin authorization.

Use fake LLM adapters in deterministic tests. Do not make normal test suites depend on live provider availability.

## 12. Dependency and environment rules

- Pin dependencies or use a lockfile.
- Keep `.env` out of Git.
- Maintain `.env.example` with placeholders.
- Do not upgrade major dependencies without running the full suite.
- Do not add packages that duplicate existing functionality without justification.
- Docker services should have health checks where practical.

## 13. Agent response format

At the end of each coding task, report:
- Summary of changes.
- Files created/modified.
- Design decisions.
- Tests executed and pass/fail results.
- Known limitations.
- Next recommended task.

If a requirement is ambiguous, identify the ambiguity and choose the safest minimal interpretation. Do not invent product requirements.
