# Krikbuzz Live — System Design

## 1. Scope

This document explains runtime behavior, concurrency, consistency, event ordering, performance, failure recovery and scale. It complements `ARCHITECTURE.md` (components) and `API_SPECIFICATION.md` (wire contracts).

## 2. Key system invariants

1. A committed ball has exactly one `(match_id, seq)`.
2. Sequence numbers strictly increase within a match.
3. A ball is persisted before it is published.
4. Score state and ball history change atomically.
5. Replay returns every committed ball after the requested cursor.
6. Live delivery is ordered per match and per client.
7. Client state advances only through contiguous sequence numbers.
8. A prediction cannot be submitted after the target over begins.
9. A prediction is settled at most once.
10. AI and moderation dependencies cannot stall the ball simulator or scoreboard path indefinitely.

## 3. Runtime flows

### 3.1 Simulator-to-fan flow

```mermaid
sequenceDiagram
    participant S as Simulator
    participant DB as PostgreSQL
    participant O as Outbox Publisher
    participant R as Redis
    participant W as WebSocket Instance
    participant C as Fan Client

    S->>DB: Transaction: allocate seq, insert ball, update score, insert outbox
    DB-->>S: Commit
    O->>DB: Read unpublished outbox
    DB-->>O: Ordered event
    O->>R: Publish match event
    R-->>W: Event
    W-->>C: JSON ball event
    C->>C: Deduplicate and apply seq
```

The outbox publisher may publish a duplicate if it crashes after Redis publish but before updating `published_at`. WebSocket consumers and clients must therefore be idempotent.

### 3.2 Reconnect and replay flow

```mermaid
sequenceDiagram
    participant C as Client
    participant W as WebSocket Server
    participant R as Live Subscription
    participant DB as PostgreSQL

    C->>W: Connect matchId=demo, since=120
    W->>R: Subscribe and confirm
    W->>DB: Read committed high-water mark H
    DB-->>W: H=123
    W->>DB: Query seq > 120 AND seq <= 123 ORDER BY seq
    DB-->>W: 121, 122, 123
    W-->>C: 121, 122, 123
    R-->>W: Buffered 124
    W-->>C: 124
    R-->>W: Live 125
    W-->>C: 125
```

The live subscription must be active before the high-water mark is captured. Buffered events are sorted and filtered against the replay cursor before delivery. A per-connection sender task serializes all writes.

### 3.3 Prediction submission and settlement

```mermaid
sequenceDiagram
    participant F as Fan
    participant API as API
    participant DB as PostgreSQL
    participant S as Settlement Worker

    F->>API: POST prediction
    API->>DB: Transaction/lock target innings state
    DB-->>API: Verify target over has not started
    API->>DB: Insert prediction with unique key
    DB-->>API: Commit
    API-->>F: 201 submitted
    S->>DB: Detect completed over
    S->>DB: Lock unique over settlement
    S->>DB: Compute runs and update predictions
    DB-->>S: Commit
```

A prediction submission racing with the first ball of an over must have a deterministic winner. Use a shared row lock or a prediction-window state row that both operations lock. The first delivery closes the window in the same transaction that commits that delivery.

## 4. Cricket scoring model

A delivery is one physical delivery attempt. It may or may not be legal.

Fields:
- batter runs,
- extras,
- total runs,
- extra type,
- legal flag,
- wicket flag and dismissal type,
- innings and over association.

Rules:
- Every physical delivery gets a new global `seq`.
- Legal-ball count increments only for legal deliveries.
- A wide and a no-ball do not increment legal-ball count.
- Byes and leg-byes can be legal.
- Over display derives from legal-ball count, not count of rows.
- Over run bucket includes all runs charged to the innings during the over, including extras.
- Wicket count follows dismissal semantics, not merely any event named wicket.

For the simulator, define and test the supported cricket rules explicitly. Avoid pretending a simplified simulator implements every edge case in the Laws of Cricket.

## 5. Sequence allocation and concurrent writers

The demo match should have one active simulator leader. Use:
- PostgreSQL advisory lock or a `simulator_leases` row with expiry/heartbeat.
- Match row lock when allocating `last_seq`.
- Unique constraint on `(match_id, seq)`.

Never allocate sequence using an in-memory counter only. A process restart would reset it and multiple workers could collide.

The transaction should increment `matches.last_seq` and insert the ball atomically. If it fails, the transaction rolls back and no sequence is considered committed.

## 6. Delivery latency budget

The one-second target is end-to-end from event commit/publish to receipt by all healthy connected evaluation clients. A practical internal budget might be:
- outbox polling/notification: 50–150 ms,
- Redis publish/subscriber hop: 10–50 ms,
- local fan-out queue: 10–100 ms,
- network/client scheduling: remaining budget.

These are engineering targets to measure, not guaranteed timings. Prefer database notification or short polling with batching for outbox wakeups; avoid a slow polling interval that consumes most of the latency budget.

Measure:
- `event_committed_at`
- `event_published_at`
- `server_send_at`
- `client_received_at`

Use synchronized clocks or monotonic timing methodology for load tests.

## 7. Backpressure and slow clients

Each WebSocket connection gets a bounded outgoing queue. The broadcaster enqueues events; a dedicated sender coroutine writes to the socket.

If a queue reaches its limit:
- do not block the match-wide publisher,
- mark the connection as lagging,
- optionally attempt a gap repair,
- disconnect if it cannot catch up,
- client reconnects using its last contiguous `seq`.

Avoid unbounded queues and avoid sequentially awaiting each socket send in one global broadcast loop.

## 8. Idempotency and delivery semantics

Exactly-once delivery over a network is not a realistic assumption. Design for at-least-once replay plus idempotent application:
- Durable event has stable `event_id`.
- Ball has stable `(match_id, seq)`.
- Client ignores already-applied sequence.
- If next event is greater than `last_seq + 1`, client detects a gap and repairs.
- Outbox publisher can retry.
- Consumer can receive duplicates.
- Database uniqueness prevents duplicate ball insertion.

The user-visible property is no missing committed deliveries after recovery, not a claim that the transport can never duplicate a message.

## 9. Prediction correctness under concurrency

Use a `prediction_windows` or `over_settlements` table:
- Unique `(match_id, innings_number, over_number)`.
- State: `open`, `locked`, `settled`.
- First ball of the target over transitions `open -> locked` in the same transaction as ball creation.
- Prediction insert locks/checks the same row.
- Settlement transitions `locked -> settled` exactly once.

If the simpler design derives lock from `innings.legal_balls`, the submission and ball-commit paths must lock the same innings/match row. Do not rely on a separate read followed by insert without transaction protection.

Bucket mapping:
- 0–5 inclusive => `0-5`
- 6–10 inclusive => `6-10`
- 11 or more => `11+`

Points:
- same bucket => 10
- adjacent bucket => 3
- otherwise => 0

## 10. Chat rate limiting

Requirement: no more than five accepted messages per user in a rolling ten-second window.

Use Redis atomic Lua script or an equivalent atomic primitive:
- key includes environment and user ID,
- use sorted set timestamps or a token bucket,
- remove expired entries,
- count current window,
- reject when count >= 5,
- add current request atomically,
- set key expiry.

Apply the limit before calling the LLM to reduce cost. Define whether moderation-rejected messages consume quota; recommended policy is to rate-limit attempts to prevent abuse and cost exhaustion, even if not accepted.

## 11. AI isolation

Commentary:
- ball committed,
- commentary job queued,
- worker calls model,
- validates output,
- stores commentary,
- emits commentary event.

Ask:
- classify question,
- map to allowlisted query,
- execute parameterized SQL,
- verify result completeness,
- phrase from facts,
- return refusal when unsupported.

Moderation:
- rate limit,
- deterministic validation,
- provider moderation,
- policy decision,
- persist/broadcast only if approved.

Set strict provider timeouts and bounded concurrency. Use a circuit breaker or temporary fallback mode when the provider is unhealthy.

## 12. Capacity and scaling

### 50-client acceptance test
Measure:
- all 50 clients connected and authenticated/authorized,
- same match subscription,
- each generated ball received by all clients,
- p95 and max publish-to-receive latency,
- zero missing sequences after reconnect,
- bounded memory and queue sizes.

### 100,000 fan discussion
Likely pressure points:
1. concurrent TCP/WebSocket connections and per-connection memory,
2. fan-out CPU and outbound network bandwidth,
3. load balancer connection limits and idle timeouts,
4. Redis publish throughput and subscriber processing,
5. database connection pool if every event causes a query,
6. slow-client queues and reconnect storms,
7. AI provider quotas if calls are not deduplicated.

Mitigations:
- separate WebSocket gateway from REST API,
- horizontal scale with shared pub/sub,
- one commentary generation per ball,
- no database query per connected fan per ball,
- cache match snapshots,
- bounded queues and backpressure,
- connection admission control,
- jittered reconnect backoff,
- durable replay independent of Pub/Sub,
- load test with realistic payloads and network conditions.

100,000 concurrent connections is a capacity target requiring infrastructure-specific benchmarking, not something guaranteed by adding Redis.

## 13. Operational observability

Metrics:
- active sockets by instance/match,
- connection churn,
- event fan-out count,
- event delivery latency histogram,
- per-client queue depth,
- replay count and replay duration,
- sequence gap count,
- outbox backlog,
- simulator heartbeat age,
- database pool wait time,
- Redis errors/latency,
- AI queue depth/latency/error rate,
- moderation and rate-limit outcomes.

Logs should include correlation IDs, match ID and sequence where appropriate. Avoid access tokens and secrets.

## 14. Disaster/recovery behavior

- API restart: clients reconnect; replay from durable balls.
- Redis restart: outbox publisher retries; reconnect repair fills gaps.
- AI outage: use fallback commentary; keep ball events live.
- Simulator restart: reacquire lease and resume from persisted state.
- DB outage: stop committing new balls; do not broadcast uncommitted state.
- Outbox backlog: alert; do not delete unprocessed rows.
