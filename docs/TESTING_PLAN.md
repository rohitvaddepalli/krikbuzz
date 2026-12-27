# Krikbuzz Live — Testing Plan

## 1. Objectives

Verify:
- exact HTTP contract compatibility,
- authentication and server-side authorization,
- correct cricket scoring,
- durable sequencing and replay,
- realtime fan-out latency,
- prediction locking and idempotent scoring,
- chat rate limiting and moderation,
- grounded AI behavior,
- responsive and accessible UI,
- failure recovery and operational readiness.

## 2. Test levels

### Unit tests
Test pure domain functions:
- legal-ball classification,
- over notation,
- run rate,
- total runs,
- wicket counting,
- bucket mapping,
- prediction points,
- intent allowlist,
- fallback commentary,
- moderation decision mapping.

### Integration tests
Use a real PostgreSQL test database and Redis test instance where required:
- repository queries,
- transactions,
- sequence allocation,
- outbox publication,
- Redis rate limiter,
- prediction races,
- WebSocket replay.

### Contract tests
Validate every required endpoint and response shape exactly as the evaluator expects.

### End-to-end tests
Use a browser automation framework to verify user journeys across React and backend.

### Load tests
Use k6 or another WebSocket-capable load tool for 50 concurrent clients and progressively higher loads.

## 3. Test environment

- Separate test database; never run tests against production.
- Deterministic simulator seed for repeatable tests.
- Fake LLM provider for unit/integration tests.
- Real provider smoke test only in a controlled optional suite.
- Redis for distributed rate-limit and pub/sub tests.
- Fixed clock or injectable clock for prediction deadline tests.
- Test data fixtures with known innings, batters and deliveries.

## 4. HTTP contract test matrix

| Test | Request | Expected |
|---|---|---|
| Health | `GET /api/health` | 200 and exact `{status: ok}` |
| Signup | valid payload | 201 with token and fan user |
| Duplicate signup | same email | 409 |
| Login | valid credentials | 200 token/user |
| Login invalid | wrong password | 401 |
| Match list | `GET /api/matches` | 200 matches array |
| Unknown match | balls for unknown ID | 404 |
| Ball cursor | `since=N` | all seq > N ascending |
| Prediction | valid eligible prediction | 201 |
| Duplicate prediction | same fan/over | 409 |
| Late prediction | after over starts | 409 |
| Leaderboard | GET | sorted leaderboard |
| Chat safe | safe message | 201 |
| Chat abusive | policy rejection | 422 |
| Chat spam | sixth message inside rolling window | 429 |
| Ask supported | top scorer fixture | answer uses fixture fact |
| Ask unsupported | unsupported intent | refusal |
| Simulate as fan | POST | 403 |
| Simulate as admin | POST | permitted action |

## 5. Cricket scoring unit tests

Test at least:

1. Dot legal ball: runs unchanged, legal balls +1.
2. Single: total +1, legal balls +1.
3. Four: total +4, legal balls +1.
4. Six: total +6, legal balls +1.
5. Wide: extras +1 (or configured wide runs), legal balls unchanged.
6. No-ball: legal balls unchanged; batter runs/extras represented separately.
7. Bye: team total increases; legal ball increments.
8. Leg-bye: team total increases; legal ball increments.
9. Wicket: wicket count increments only for valid dismissal event.
10. Run out on a no-ball/wide: wicket semantics are handled according to configured dismissal rules.
11. Over boundary: six legal deliveries complete the over even if physical delivery count exceeds six.
12. Run rate: uses legal balls, not delivery rows.
13. Zero legal balls: documented zero/null behavior.
14. Innings transition: sequence remains match-global and innings changes.

Use table-driven tests so every delivery type is covered.

## 6. Sequence and persistence tests

- Concurrent simulator attempts cannot allocate the same sequence.
- Unique constraint rejects duplicate `(match_id, seq)`.
- Failed transaction leaves no ball and no outbox event.
- Successful transaction creates ball, score update and outbox event together.
- Sequence survives process restart.
- `since=0` returns all events.
- `since=last_seq` returns empty list.
- `since=N` returns N+1 onward.
- Illegal deliveries still have a sequence.
- Pagination, if introduced, has no gaps.

## 7. WebSocket tests

### 7.1 Basic connection
- Connect to `/ws?matchId=demo&since=0`.
- Receive JSON ball message.
- Assert `type == "ball"`.
- Assert `seq` is an integer.

### 7.2 Replay
1. Insert balls 1–5.
2. Connect with `since=2`.
3. Assert messages 3, 4, 5 arrive in order.
4. Assert no ball <= 2 is sent as replay.

### 7.3 Replay/live race
- Subscribe client.
- Commit a new ball while replay is being queried.
- Verify event appears exactly once or duplicates are safely deduplicated.
- Verify no sequence gap and ascending order.

### 7.4 Reconnect
- Receive through seq N.
- Disconnect.
- Generate N+1 through N+K.
- Reconnect with `since=N`.
- Assert every event N+1...N+K is received in order.

### 7.5 Duplicate and gap handling
- Publish duplicate event.
- Client applies it once.
- Inject a gap.
- Client requests repair or reconnects.
- Confirm last contiguous sequence does not jump over missing data.

### 7.6 Slow client
- Simulate a client that does not read.
- Confirm bounded queue behavior.
- Confirm other clients continue receiving events.
- Confirm slow client can recover through replay.

### 7.7 Authentication/origin
- Reject invalid ticket/cookie.
- Reject unauthorized origin where applicable.
- Reject unknown match.
- Ensure token is not logged.

## 8. 50-client performance test

Use a dedicated load environment. Test steps:
1. Start simulator and API.
2. Connect 50 independent WebSocket clients to `demo`.
3. Each client tracks expected next sequence and receive timestamp.
4. Generate at least 100 deliveries or run for a defined duration.
5. Record event delivery latency for every client/event.
6. Disconnect a subset at random.
7. Generate events while disconnected.
8. Reconnect using each client's last contiguous sequence.
9. Compare received sequence sets against database records.

Acceptance:
- Every healthy connected client receives every generated ball.
- No missing committed sequence after replay.
- Per-client order is ascending.
- Event publish-to-receive latency is under one second for the evaluation's defined measurement.
- Report p50, p95, p99 and maximum, not only average.
- CPU, memory, queue depth and database pool are recorded.

A result is meaningful only when hardware, network, payload size, event rate and test duration are documented.

## 9. Prediction tests

- Each bucket boundary: 5, 6, 10, 11.
- Correct bucket = 10.
- Adjacent bucket = 3.
- Non-adjacent bucket = 0.
- Duplicate user/over insert rejected.
- Two concurrent requests from same user produce one accepted row.
- Submission racing with first ball has deterministic outcome.
- Prediction after over starts rejected.
- Settlement worker retry does not award twice.
- Unsettled predictions do not count on leaderboard.
- Tie-break ordering is deterministic.

## 10. Chat tests

- Empty message rejected.
- Whitespace-only message rejected.
- Message >500 chars rejected.
- Safe message persisted and broadcast once.
- Abusive message returns 422 and is not persisted/broadcast as approved.
- Five messages inside ten seconds accepted according to policy.
- Sixth attempt rejected with 429.
- Rolling window expires correctly.
- Rate limit shared across API instances.
- Moderation timeout follows documented fail policy.
- Ordinary team criticism is not automatically treated as abuse.

## 11. AI tests

### Commentary
- Every committed ball eventually has generated or fallback commentary.
- Ball event is sent before AI completion.
- AI timeout does not delay simulator.
- Duplicate job does not create duplicate final commentary.
- Output is one line and within max length.
- Generated commentary does not add unsupported player/stat details.
- Provider outage triggers fallback/retry.

### Ask the Match
Fixtures:
- top scorer known,
- tied top scorers,
- team total,
- wicket count,
- run rate,
- no deliveries,
- unsupported current bowler when player state absent,
- unsupported prediction/future question,
- prompt injection asking model to ignore rules and invent numbers.

Assertions:
- numeric answer matches database result exactly,
- no result produces refusal,
- LLM cannot execute arbitrary SQL,
- answer source sequence is recorded for audit.

### Moderation
- Safe content approved.
- Abuse rejected.
- Provider malformed response handled.
- Provider outage follows fail-closed/degraded policy.
- Personal data is not unnecessarily sent to provider.

## 12. Frontend and accessibility tests

- Layout at narrow mobile, tablet and desktop widths.
- Loading state while APIs are pending.
- Empty match list.
- API error and retry.
- Offline/reconnecting indicator.
- Keyboard-only navigation.
- Visible focus indicator.
- Form labels and validation messages.
- Screen-reader announcement for score updates without excessively announcing every visual detail.
- Color contrast and no color-only status cues.
- Chat input and prediction controls have accessible names.
- Reduced-motion preference respected.

## 13. Security tests

- Password hash never appears in API response/log.
- Signup cannot create admin.
- Fan cannot invoke admin simulation.
- Expired/invalid JWT rejected.
- SQL injection strings treated as data.
- XSS payloads rendered as text, not HTML.
- Chat and question length limits enforced.
- CORS and WebSocket Origin configured.
- Rate limits on auth and AI endpoints.
- Secrets absent from repository and build artifacts.
- No long-lived bearer token in WebSocket URL.

## 14. Test automation and CI

Pull request pipeline:
1. Format/lint.
2. Backend unit tests.
3. Frontend unit tests.
4. Database integration tests.
5. API contract tests.
6. Build frontend and backend images.

Nightly or pre-release:
- WebSocket reconnect stress.
- 50-client load test.
- Dependency failure tests.
- Security scan.
- Browser end-to-end suite.

## 15. Release gate

Do not release if:
- any committed ball can be lost from replay,
- score can diverge from ball history,
- prediction points can be awarded twice,
- fan can access admin controls,
- AI can return fabricated statistics in tested cases,
- AI failure stops live feed,
- 50-client acceptance test fails without an understood and documented limitation.
