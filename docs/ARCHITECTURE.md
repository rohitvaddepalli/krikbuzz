# Krikbuzz Live — Architecture

**Version:** 1.0  
**Architecture style:** Modular monolith + independent workers + event-driven delivery  
**Primary stack:** React, FastAPI, PostgreSQL, Redis, Gemini-compatible provider interface

## 1. Architecture principles

1. **Durability before delivery:** persist a ball before publishing it.
2. **One source of truth:** PostgreSQL owns match facts and durable history.
3. **Sequence everything:** each match has a monotonically increasing sequence.
4. **Separate critical and non-critical work:** scoreboard delivery is critical; AI commentary is not.
5. **Server owns rules:** roles, prediction deadlines, scoring and moderation are enforced by backend code.
6. **Replay from durable data:** WebSocket is a transport, not the event store.
7. **Idempotent workers:** retries must not create duplicate balls, commentary or prediction awards.
8. **Scale only where needed:** start as a modular monolith; add Redis and more instances without rewriting domain logic.

## 2. Logical architecture

```mermaid
flowchart TB
    Browser[React Web Client]
    LB[Reverse Proxy / Load Balancer]
    API1[FastAPI Instance A]
    API2[FastAPI Instance B]
    DB[(PostgreSQL)]
    Redis[(Redis)]
    Simulator[Simulator Worker]
    Outbox[Outbox Publisher]
    AIWorker[AI Worker]
    Gemini[LLM Provider]

    Browser <-->|HTTPS + WebSocket| LB
    LB --> API1
    LB --> API2
    API1 <--> DB
    API2 <--> DB
    Simulator --> DB
    DB --> Outbox
    Outbox --> Redis
    Redis --> API1
    Redis --> API2
    DB --> AIWorker
    AIWorker --> Gemini
    AIWorker --> DB
    API1 --> DB
    API2 --> DB
```

For local development, one API instance and one Redis/PostgreSQL instance are sufficient. The simulator and workers should still be separate processes so their lifecycle is explicit.

## 3. Deployment components

### 3.1 React client
Responsibilities:
- Authentication UI and token/session handling.
- Fetch match snapshot and ball history.
- Maintain `last_contiguous_seq`.
- Connect/reconnect to WebSocket.
- Deduplicate events by `(matchId, seq)`.
- Render score, feed, predictions, leaderboard, chat and Ask the Match.
- Expose connection status and stale-data indication.

The client must not calculate authoritative scores or decide whether a prediction is eligible. It may render derived values for convenience, but server responses are authoritative.

### 3.2 FastAPI application
Modules:
- `api`: HTTP routes and request/response schemas.
- `auth`: password hashing, JWT validation and role dependencies.
- `domain`: cricket scoring, prediction rules and match invariants.
- `repositories`: database access.
- `services`: orchestration and transactions.
- `websocket`: connection lifecycle, replay and local fan-out.
- `events`: event envelope and publisher interfaces.
- `ai`: provider abstraction and AI use cases.

Keep route handlers thin. Business rules belong in domain/services modules and should be testable without starting an HTTP server.

### 3.3 PostgreSQL
Stores:
- Users and roles.
- Matches and innings state.
- Ball deliveries and per-match sequence.
- Predictions and settlement.
- Chat messages and moderation decisions.
- Transactional outbox events.
- Optional AI commentary and summaries.

Use transactions for operations that must change together. Use constraints to enforce uniqueness and valid states even if application code has a bug.

### 3.4 Redis
Initial uses:
- Pub/Sub for low-latency event fan-out between API instances.
- Atomic rolling-window rate limiting for chat.
- Optional cached match snapshot and leaderboard.

Redis Pub/Sub is not durable. A disconnected subscriber misses messages. PostgreSQL replay or Redis Streams must be used for recovery. Redis documentation describes Pub/Sub as at-most-once delivery and recommends Streams when stronger persistence semantics are required.

### 3.5 Simulator worker
- Ensures match `demo` exists.
- Generates a valid delivery according to simulator state.
- Uses a database transaction to allocate sequence and persist ball, update match state and insert outbox event.
- Sleeps or schedules the next delivery so the interval is never greater than three seconds under normal operation.
- Uses a distributed lease/advisory lock so only one simulator leader generates a given match at a time.
- Exposes heartbeat and last-generated timestamp.

Do not run the simulator as a FastAPI startup background task in every API worker; multiple instances would accidentally generate duplicate match streams.

### 3.6 Outbox publisher
- Reads unpublished outbox rows in sequence order.
- Publishes event payloads to Redis.
- Marks events published only after successful publish.
- Retries failures with backoff.
- Must tolerate duplicate publication if it crashes after publish but before marking the row.
- Consumers therefore deduplicate by event ID or `(match_id, seq)`.

For stronger durable consumer processing, use Redis Streams or a dedicated broker. The database outbox remains the transaction boundary.

### 3.7 AI worker
- Consumes commentary jobs from durable queue/outbox.
- Calls the configured LLM provider with minimal structured data.
- Validates output and persists it.
- Publishes a separate `commentary` event.
- Applies timeouts, retry limits, provider quotas and deterministic fallback.
- Never blocks ball event delivery.

## 4. Event model

Use a common envelope:

```json
{
  "event_id": "uuid",
  "event_type": "ball",
  "match_id": "demo",
  "seq": 42,
  "occurred_at": "2026-12-26T10:00:00Z",
  "schema_version": 1,
  "data": {}
}
```

Required ball event fields:
- `type`: `"ball"` for the contract.
- `seq`: increasing integer.
- `match_id`.
- `innings`.
- `over_number`.
- `delivery_number` or display over notation.
- `runs_batter`, `extras`, `total_runs`.
- `is_legal`.
- `wicket` and dismissal type when applicable.
- score snapshot or sufficient data for a client to refresh.

The public WebSocket payload must preserve the evaluator's required `type` and `seq` fields. Additional fields are additive and documented.

Other event types:
- `commentary`
- `chat_message`
- `leaderboard_update`
- `prediction_settled`
- `match_state`

## 5. Ball transaction and event publication

Recommended transaction:

1. Lock the match row or sequence allocator.
2. Verify simulator lease and match state.
3. Allocate `seq = last_seq + 1`.
4. Validate the delivery.
5. Insert ball row.
6. Update match snapshot / innings state.
7. Insert outbox row containing the event.
8. Commit.

The publisher later reads the outbox and publishes to Redis.

This ensures a ball cannot be published as committed when its database transaction rolled back. PostgreSQL transactions provide all-or-nothing behavior for grouped changes.

## 6. WebSocket connection lifecycle

Endpoint:
`/ws?matchId=<id>&since=<seq>`

Recommended algorithm:
1. Validate match ID, `since` and connection authentication.
2. Accept socket and register it in a local match room.
3. Subscribe to the match's live event stream before replay begins.
4. Buffer incoming live events for that socket.
5. Read a consistent committed high-water mark H.
6. Query `seq > since AND seq <= H ORDER BY seq`.
7. Send replay events in ascending order.
8. Drain buffered events with `seq > H` in ascending order.
9. Continue live mode through a per-connection ordered queue.
10. Ignore duplicates at or below the last sent sequence.
11. If a gap is detected, pause live delivery and repair from durable storage.
12. Disconnect slow consumers whose bounded queue overflows; they can replay on reconnect.

The registration-before-replay step closes the race where a new event could be committed after the replay query but before live subscription. The exact implementation must ensure the subscription is confirmed before capturing H.

### Sequence semantics
- `seq` is scoped to a match and strictly increasing.
- It is allocated transactionally.
- It is not the over ball number.
- Wides/no-balls receive their own sequence because they are deliveries.
- Sequence gaps are not silently skipped.
- Client persists only the highest contiguous sequence it has applied.

## 7. Authentication and security boundaries

- Passwords use Argon2id or another approved adaptive password hash.
- JWT signing key comes from secret management, not source control.
- Role is read from trusted server-side user state or validated claims.
- Public signup cannot select `admin`.
- WebSocket authentication should use a secure same-site cookie or a short-lived single-use ticket. Avoid long-lived bearer tokens in query strings because URLs can be logged.
- Enforce origin checks for browser WebSockets.
- Validate message sizes, payload schemas and match access.
- Apply rate limits to login, signup, chat and AI endpoints.
- Use HTTPS/WSS in deployed environments.
- Redact secrets and tokens from logs.

## 8. Frontend architecture

Suggested structure:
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

A `useMatchSocket` hook owns socket lifecycle, reconnect backoff, last sequence and event dispatch. A normalized match store owns current match state. Components subscribe to relevant slices rather than each opening their own socket.

## 9. Scalability path

### Stage 1 — local/single instance
- One API process.
- One simulator process.
- PostgreSQL.
- In-process WebSocket manager.
- AI worker can be a separate process.

### Stage 2 — two API instances
- Load balancer with WebSocket support.
- Redis Pub/Sub for cross-instance fan-out.
- Every instance subscribes to match channels.
- Durable replay from PostgreSQL.
- Shared rate-limit state in Redis.

### Stage 3 — larger audience
- Separate WebSocket gateway from REST API.
- Redis Streams or Kafka for durable event pipeline if required.
- Read replicas and partitioning/retention strategy for ball/event tables.
- Snapshot cache for match state.
- Regional edge distribution where latency warrants it.
- Backpressure, connection quotas and load shedding.
- Capacity tests using realistic message size and connection duration.

No architecture diagram alone proves a capacity target. Validate actual limits with load tests and production telemetry.

## 10. Failure handling

| Failure | Expected behavior |
|---|---|
| Gemini unavailable | Ball feed continues; commentary fallback or delayed retry |
| Redis unavailable | Outbox accumulates; local service may continue in degraded single-instance mode; alert |
| API instance restarts | Clients reconnect and replay from PostgreSQL |
| Simulator restarts | Lease/heartbeat detects stale worker; next leader resumes from persisted match state |
| DB unavailable | Do not claim a ball committed or broadcast it; retry and alert |
| Slow client | Bounded queue; disconnect and replay later |
| Duplicate outbox publish | Consumer deduplicates by event ID/sequence |
| AI returns unsupported claims | Validate against input schema; reject and use fallback |

## 11. Architecture decisions (ADRs)

### ADR-001: Modular monolith first
Reason: lower operational complexity while preserving module boundaries.

### ADR-002: PostgreSQL is authoritative
Reason: durable transactional records and queryability for replay and grounded answers.

### ADR-003: Redis Pub/Sub is transport only
Reason: low-latency fan-out, but it is not the durable event log.

### ADR-004: Asynchronous AI
Reason: model latency and provider failure must not delay the scoreboard.

### ADR-005: Per-match sequence
Reason: simple deterministic ordering and replay cursor for each match.

## 12. References
- FastAPI WebSockets: https://fastapi.tiangolo.com/advanced/websockets/
- Redis Pub/Sub semantics: https://redis.io/docs/latest/develop/pubsub/
- PostgreSQL transactions: https://www.postgresql.org/docs/current/tutorial-transactions.html
- OWASP Password Storage: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
