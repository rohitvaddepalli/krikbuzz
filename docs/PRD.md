# Krikbuzz Live — Product Requirements Document

**Version:** 1.0  
**Status:** Implementation baseline  
**Product type:** Mobile-first, real-time cricket match centre  
**Primary demo match:** `demo`

## 1. Product summary

Krikbuzz Live is a real-time cricket match centre where fans follow a live match, receive ball-by-ball updates, predict the next over, compete on a leaderboard, chat with other fans, and ask an AI assistant questions grounded in stored match data.

The initial release uses an always-live simulated match. A simulator continuously generates deliveries for match `demo`, at a rate of at least one delivery every three seconds. The simulator is independent of browser sessions and API request lifecycles.

The product is evaluated on contract compatibility, correct cricket scoring, reliable WebSocket delivery and replay, prediction correctness, moderated chat, grounded AI, engineering quality and usability.

## 2. Problem statement

During a live match, fans expect score changes to appear quickly and consistently. A conventional page refresh or short-interval polling approach can be wasteful and may not provide reliable recovery after a network interruption. Fans also want more than a score: they want context, participation and a way to ask questions about the match.

Krikbuzz Live addresses this with:
- A persistent real-time connection for match events.
- A durable ball history that supports replay after reconnect.
- A prediction game with server-enforced deadlines and scoring.
- Match chat with rate limiting and moderation.
- AI commentary and a question-answering experience constrained by verified match data.

## 3. Goals

### 3.1 Product goals
1. Let a fan open the `demo` match and see a current scorecard.
2. Deliver every committed ball event to connected fans in sequence order.
3. Let disconnected fans recover every missed ball using their last acknowledged sequence.
4. Let authenticated fans submit one prediction per eligible over before that over starts.
5. Score predictions consistently and expose a leaderboard.
6. Provide match chat with a limit of five accepted messages per user in any rolling ten-second window.
7. Generate concise AI commentary for every ball asynchronously.
8. Answer supported match questions from database-derived facts and refuse unsupported questions.
9. Provide a responsive, accessible interface with loading, empty and error states.

### 3.2 Engineering goals
- Preserve the supplied HTTP and WebSocket contract.
- Keep PostgreSQL as the durable source of truth.
- Use a transactional outbox so committed ball events can be published after process restarts.
- Keep simulator and AI workloads outside request handlers.
- Make core business rules testable without external AI services.
- Support at least two application instances using Redis event distribution as a scale-out path.

## 4. Non-goals for the initial release

- Official live cricket data feeds or licensed score ingestion.
- Real-money betting, gambling, prizes or payments.
- Private messaging or user-to-user following.
- Full tournament administration.
- Arbitrary user-generated SQL or unrestricted LLM tool execution.
- Guaranteeing 100,000 concurrent users on a small demo deployment.
- Advanced player tracking, video streaming or ball trajectory analysis.

## 5. Target users and roles

### Fan
A registered or permitted visitor who follows a match, views the score and commentary, submits predictions, participates in chat and asks match questions. The API contract requires authenticated writes. Public read access may be enabled for match list and ball history, subject to deployment policy.

### Admin
A trusted operator who can invoke administrative simulation controls and manage demo operations. Admin status is assigned only through a trusted provisioning path; public signup always creates a `fan`.

### System workers
Non-human processes: simulator, outbox publisher, commentary worker, prediction settlement worker and maintenance jobs. Workers authenticate to infrastructure using service credentials, not fan JWTs.

## 6. Core user journeys

### 6.1 Follow a live match
1. User opens the matches page.
2. Client requests `GET /api/matches`.
3. User selects match `demo`.
4. Client fetches the latest match snapshot and recent balls.
5. Client opens `/ws?matchId=demo&since=<last_seq>`.
6. Server replays missing balls, then streams new ball events.
7. Client updates the scoreboard and feed without a full-page reload.

### 6.2 Recover after a disconnect
1. Client records the highest contiguous sequence applied.
2. Network drops.
3. Client reconnects with that sequence as `since`.
4. Server subscribes to live events, captures a committed high-water mark, replays the gap and drains buffered live events.
5. Client deduplicates by `(match_id, seq)` and resumes live display.

### 6.3 Submit an over prediction
1. Client displays the currently open prediction target.
2. Fan chooses `0-5`, `6-10` or `11+`.
3. API verifies identity, match/innings/over eligibility and deadline.
4. Database uniqueness prevents duplicate submissions.
5. When the over completes, settlement computes the actual bucket and awards points once.
6. Leaderboard reflects the result.

### 6.4 Send chat
1. Fan submits a message.
2. API authenticates, validates length and applies rate limiting.
3. Moderation checks the content.
4. Safe message is persisted and broadcast.
5. Rejected abusive content returns HTTP 422 and is not broadcast.

### 6.5 Ask the match
1. User asks a question.
2. System classifies it into an allowlisted intent.
3. A deterministic query retrieves facts from match records.
4. If required facts are absent, the system refuses.
5. AI may phrase the verified result, but cannot add unsupported facts.

## 7. Functional requirements

### M1 — Authentication and roles
- Signup accepts `email`, `password`, `name`.
- Login accepts `email`, `password`.
- Both return `{token, user}`.
- Passwords are stored as adaptive hashes; never plaintext.
- JWTs are validated server-side.
- New public accounts receive role `fan`.
- Admin-only operations enforce role on the server.
- Client-supplied role values are ignored.

### M2 — Live feed and score
- Every delivery receives an increasing integer `seq` scoped to a match.
- Every delivery is persisted before it is eligible for broadcast.
- Ball history endpoint returns every ball with `seq > since`, ordered ascending.
- Scoreboard reflects committed deliveries.
- Overs count legal deliveries only.
- Extras, wickets and innings transitions are represented explicitly.
- Run rate is calculated from runs and legal balls, with a defined zero-ball behavior.

### M3 — Realtime
- WebSocket endpoint is `/ws?matchId=<id>&since=<seq>`.
- Ball events are JSON with `type: "ball"` and integer `seq`.
- Connected clients receive events in increasing sequence order.
- Reconnect replay is gap-free relative to the durable event log.
- Server handles duplicate events idempotently at the client.
- A slow client cannot block the match-wide broadcaster.
- Target: each event reaches all healthy test clients within one second under the defined 50-client evaluation test.

### M4 — Predictions
- One prediction per user, match, innings and over.
- Allowed buckets: `0-5`, `6-10`, `11+`.
- Prediction closes atomically when the target over starts.
- Correct bucket awards 10 points.
- Adjacent bucket awards 3 points.
- Non-adjacent bucket awards 0 points.
- Settlement is idempotent and occurs once per completed over.
- Leaderboard is derived from settled prediction points.

### M5 — Fan chat
- Chat messages are scoped to a match.
- Rate limit is at most five accepted messages per user in a rolling ten-second window.
- Message length and content type are validated.
- Moderation occurs before persistence and broadcast.
- Abusive content returns HTTP 422.
- Chat is persisted before it is broadcast.
- Rate limiting and moderation failure policies are documented and observable.

### M6 — AI
- Commentary is generated once per ball, not once per fan.
- Commentary is asynchronous and never delays ball persistence or ball fan-out.
- Commentary input contains only the delivery facts needed for the line.
- Commentary output is bounded in length and validated.
- Ask-the-match answers are grounded in stored data.
- Unsupported questions are refused.
- The LLM cannot execute arbitrary SQL or directly mutate match state.
- Provider timeouts, quota errors and invalid responses have fallbacks.

### M7 — Product quality
- Mobile-first responsive layout.
- Semantic headings, buttons, labels and form controls.
- Keyboard-operable navigation and controls.
- Screen-reader labels for score and live status.
- Loading, empty, offline/reconnecting and error states.
- Clear distinction between live data and AI commentary.
- No essential information communicated by color alone.

## 8. Good-to-have and bonus requirements

### G1 — Two-instance scaling
- Two API/WebSocket instances can serve fans simultaneously.
- Redis distributes match events between instances.
- Durable replay still comes from PostgreSQL or a durable event log, not Pub/Sub.

### G2 — Innings summary
- At innings completion, generate three factual highlights.
- Each highlight must cite or reference stored events/statistics.
- Summary generation is asynchronous and retryable.

### Bonus
- Push notifications for wickets.
- PWA shell and offline last-known scorecard.
- Voice input/output for Ask the Match.

## 9. Acceptance criteria

The release is accepted when:
- All required routes return the documented schemas and status codes.
- Signup/login work and fan/admin authorization is enforced.
- The `demo` simulator runs without a browser connected and generates a delivery at least every three seconds.
- Score calculations pass tests for wides, no-balls, byes, leg-byes, wickets and innings boundaries.
- A client reconnecting from sequence N receives every committed event after N in ascending order, without a gap.
- 50-client test meets the one-second delivery target under documented test conditions.
- Duplicate and late predictions are rejected.
- Prediction scoring awards 10/3/0 correctly and only once.
- Chat rate limiting and moderation behavior pass tests.
- AI commentary failures do not stop live delivery.
- Ask-the-match never fabricates unavailable statistics.
- README documents local setup, environment variables, migrations, workers, tests and deployment.

## 10. Product analytics and operational metrics

Track:
- Active WebSocket connections per instance and match.
- Event publish-to-client latency (p50, p95, p99).
- Sequence gaps and duplicate events observed by clients.
- Reconnect count and replay size.
- Simulator event interval.
- Outbox backlog and oldest unpublished event age.
- AI commentary queue age, latency, error rate and fallback rate.
- Moderation latency and rejection count.
- Chat rate-limit rejections.
- Prediction submission and settlement counts.
- API error rates and database pool saturation.

Do not log passwords, JWTs, full sensitive credentials or unnecessary personal data.

## 11. Assumptions and open decisions

- `demo` is the initial always-live match and may use fictional team/player data clearly marked as simulated.
- Match reads may be public; predictions and chat require authentication.
- JWT access-token expiry and refresh strategy must be selected during implementation.
- WebSocket authentication uses a secure cookie or short-lived, single-use connection ticket; do not place a long-lived bearer token in a URL.
- The initial simulator may implement a controlled subset of cricket laws, but unsupported dismissal/extra cases must be explicit and tested.
- Redis is optional for a single-process local setup but required for multi-instance fan-out.
- AI provider/model is configurable through environment variables.

## 12. Definition of done

A feature is done only when implementation, tests, API behavior, failure handling, documentation and a demonstrable user flow are complete. A visually complete screen with mocked behavior is not considered complete.
