# Krikbuzz Live — Development Plan

## 1. Delivery approach

Build in vertical milestones. Each milestone should produce a running, testable increment. Backend correctness and contract compatibility come before visual polish. Keep the simulator and workers independently runnable.

Recommended sequence:
1. Repository and infrastructure foundation.
2. Database models and migrations.
3. Authentication and roles.
4. Cricket domain/scoring engine.
5. Simulator and durable event outbox.
6. Ball-history API.
7. WebSocket replay and live fan-out.
8. Predictions and settlement.
9. Chat, rate limiting and moderation.
10. AI commentary and Ask the Match.
11. React experience.
12. Load testing, deployment and walkthrough preparation.

## 2. Milestones and exit criteria

### M0 — Repository foundation
Tasks:
- Create `frontend/`, `backend/`, `docs/`.
- Add `.gitignore`, `.env.example`, README.
- Add formatting/lint/test configuration.
- Add Docker Compose for PostgreSQL and Redis.
- Add CI pipeline for lint and tests.

Exit:
- New developer can start infrastructure from documented commands.
- No secrets committed.

### M1 — Backend foundation
Tasks:
- FastAPI app and settings.
- SQLAlchemy 2.x async or sync strategy selected consistently.
- PostgreSQL session lifecycle.
- Alembic migration setup.
- `/api/health`.
- Structured logging and request IDs.

Exit:
- Health contract passes.
- DB connection and migration smoke test pass.

### M2 — Auth and roles
Tasks:
- User model.
- Argon2id password hashing.
- Signup/login schemas and routes.
- JWT issue/validation.
- `get_current_user` and `require_role("admin")`.
- Admin bootstrap command from environment.

Exit:
- Signup always creates fan.
- Duplicate email rejected.
- Invalid login rejected.
- Fan cannot call admin endpoint.

### M3 — Cricket domain and simulator
Tasks:
- Delivery model and scoring service.
- Legal delivery rules.
- Innings state.
- Per-match sequence allocation.
- Simulator probability configuration.
- Simulator lease/leader election.
- Idempotent seed of `demo`.
- Ball and outbox transaction.

Exit:
- Simulator runs without browser/API requests.
- Generates a delivery at least every three seconds in normal operation.
- Restart resumes from persisted state.
- Unit tests cover scoring edge cases.

### M4 — Ball history and match snapshot
Tasks:
- `GET /api/matches`.
- `GET /api/matches/{id}` (recommended).
- `GET /api/matches/{id}/balls?since=`.
- Query indexes.
- Stable response schemas.

Exit:
- Every committed delivery after cursor is returned in ascending order.
- Score snapshot reconciles with ball records.

### M5 — Realtime
Tasks:
- WebSocket route and authentication strategy.
- Local connection manager.
- Match room membership.
- Outbox publisher.
- Redis Pub/Sub adapter.
- Replay/live handoff.
- Per-client bounded queue.
- Client reconnect hook and sequence tracking.

Exit:
- Reconnect test has no missing sequence.
- Live events ordered.
- 50-client latency test meets one-second requirement under documented environment.
- Slow client does not stall other clients.

### M6 — Predictions
Tasks:
- Prediction and prediction-window/settlement tables.
- Atomic lock on first delivery of over.
- Unique user/match/innings/over constraint.
- Settlement worker.
- Leaderboard query.
- Prediction UI.

Exit:
- Late and duplicate predictions rejected.
- Scoring 10/3/0 verified.
- Settlement can be retried without double awards.

### M7 — Chat
Tasks:
- Chat model and history query.
- Redis atomic rate limiter.
- Moderation provider abstraction.
- Message persistence/outbox.
- HTTP 422 moderation rejection.
- Realtime chat event.
- UI states.

Exit:
- Five-per-ten-second limit verified across two API instances.
- Rejected content is not broadcast.
- Provider outage follows documented policy.

### M8 — AI
Tasks:
- Provider interface and Gemini adapter.
- Durable commentary jobs.
- Prompt and output validation.
- Deterministic fallback.
- Ask intent registry and repository queries.
- Grounded answer generation.
- AI request limits and telemetry.

Exit:
- AI failure cannot delay ball event.
- One commentary result per ball.
- Unsupported questions refuse.
- Numeric answer tests prove values originate from DB fixtures.

### M9 — Frontend
Tasks:
- React app shell and routing.
- Match list and live match page.
- Scoreboard and ball feed.
- Predictions and leaderboard.
- Chat and Ask the Match.
- Auth forms and admin panel.
- Responsive and accessibility pass.
- Offline/reconnecting status.

Exit:
- All core journeys work against real backend.
- No mandatory feature depends on mock data.

### M10 — Release hardening
Tasks:
- Contract test suite.
- Unit/integration tests.
- 50-client load test.
- Reconnect chaos tests.
- Security checks.
- Docker production images.
- Deployment and environment setup.
- README and walkthrough notes.

Exit:
- Required evaluator contract passes.
- Logs/metrics reveal simulator, outbox, WebSocket and AI health.
- Demo match starts automatically after deployment.

## 3. Suggested schedule

For one developer working approximately 4–5 focused hours per day:
- Days 1–2: foundation, database and auth.
- Days 3–4: scoring and simulator.
- Days 5–6: event outbox and WebSocket replay.
- Day 7: predictions.
- Day 8: chat and moderation.
- Days 9–10: AI.
- Days 11–13: frontend integration and polish.
- Days 14–15: testing, deployment and walkthrough.

This is a planning estimate. If the 50-client test or reconnect ordering is not reliable, extend realtime work rather than hiding the problem with UI polish.

## 4. Branching and commit strategy

Suggested branches:
- `main`: stable, deployable.
- `feature/auth`
- `feature/simulator`
- `feature/websocket-replay`
- `feature/predictions`
- `feature/chat-moderation`
- `feature/ai`
- `feature/frontend`

Commit examples:
- `chore: scaffold FastAPI and React applications`
- `feat(auth): add signup login and role dependencies`
- `feat(simulator): persist sequenced demo deliveries`
- `feat(realtime): add replay-before-live websocket flow`
- `feat(predictions): add atomic locking and settlement`
- `feat(ai): add grounded match question answering`
- `test(realtime): cover reconnect gaps and duplicate events`

Keep commits small enough to review and revert.

## 5. Environment variables

Example `.env.example`:
```dotenv
APP_ENV=development
APP_SECRET_KEY=replace-me
JWT_SECRET_KEY=replace-me
JWT_ACCESS_TOKEN_MINUTES=30

DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/krikbuzz
REDIS_URL=redis://localhost:6379/0

SIMULATOR_ENABLED=true
SIMULATOR_MATCH_ID=demo
SIMULATOR_INTERVAL_SECONDS=3

AI_PROVIDER=gemini
AI_API_KEY=
AI_MODEL=
AI_TIMEOUT_SECONDS=5
AI_MAX_CONCURRENCY=4

CORS_ORIGINS=http://localhost:5173
```

Use a secret manager or deployment platform secrets in production. `.env.example` contains placeholders only.

## 6. Definition of done per task

- Acceptance criteria written.
- Code implemented in the correct module.
- Unit tests for domain rules.
- Integration/contract test for external behavior.
- Error and dependency failure behavior considered.
- No secret or personal data leaked in logs.
- README/docs updated if behavior or setup changed.
- Agent-generated code reviewed and understood.
- Feature demonstrated with real backend data.

## 7. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Simulator runs once per API worker | Run as independent worker with lease |
| Sequence collision | Transactional allocation and unique constraint |
| Reconnect race | Subscribe-before-high-water-mark replay protocol |
| Pub/Sub message loss | Durable DB replay; optional Streams |
| Slow socket blocks fan-out | Per-client bounded queues |
| Prediction race at over start | Shared row lock/window state |
| Duplicate settlement | Unique settlement record and transaction |
| AI blocks score | Separate async worker and bounded timeout |
| Hallucinated statistics | Allowlisted intents and database facts |
| Scope creep | Complete mandatory acceptance criteria first |

## 8. Demo walkthrough checklist

- Start services from clean environment.
- Show `GET /api/health`.
- Sign up as fan and inspect role.
- Show fan blocked from admin route.
- Show simulator generating balls without browser.
- Open two clients and show synchronized score.
- Disconnect one client, allow several balls, reconnect and show replay.
- Submit prediction, attempt duplicate and late submission.
- Show settlement and leaderboard.
- Send safe and abusive chat examples.
- Ask a supported question and an unsupported question.
- Stop AI provider temporarily and show ball feed continues.
- Explain Redis Pub/Sub limitation and durable replay.
- Show 50-client load test output and measured latency.
