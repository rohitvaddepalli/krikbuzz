# Krikbuzz Live — Feature Catalogue

**Legend:** P0 = mandatory for evaluation; P1 = important quality/reliability; P2 = bonus/future.

## 1. Match discovery and scoreboard

### F-001 Match list — P0
- Show available matches.
- Display teams, status, score, overs and run rate.
- Open a selected match.
- Initial match: `demo`.

Acceptance:
- `GET /api/matches` provides the data.
- UI handles loading, empty and error states.
- Simulated match is clearly labeled.

### F-002 Live scoreboard — P0
- Runs, wickets, overs, run rate and innings.
- Current match status.
- Score updates from committed ball events.
- Legal deliveries alone advance overs.

Acceptance:
- Score reconciles with ball history.
- Wide/no-ball does not advance legal-ball count.
- UI shows stale/reconnecting status when socket is unavailable.

### F-003 Ball-by-ball feed — P0
- Display every delivery in sequence.
- Show runs, extras, wicket and commentary.
- Preserve order.
- Support loading older events if history is paginated.

Acceptance:
- Each event is keyed by `(match_id, seq)`.
- No duplicate visual entries.
- Gaps trigger repair.

## 2. Simulator and realtime

### F-010 Always-live simulator — P0
- Match ID `demo`.
- At least one delivery every three seconds.
- Runs independently of clients.
- Persists every delivery.
- Resumes after process restart.
- Uses one active simulator leader.

### F-011 WebSocket live feed — P0
- Endpoint `/ws?matchId=<id>&since=<seq>`.
- Ball message includes `type` and `seq`.
- Fan-out to all healthy clients.
- Per-match ordering.

### F-012 Reconnect replay — P0
- Client remembers highest contiguous sequence.
- Server replays all later committed events.
- Live events buffered during replay.
- No gaps during handoff.
- Duplicates are safely ignored.

### F-013 Multi-instance fan-out — P1
- Redis Pub/Sub transports events between instances.
- Database remains replay source.
- Connection rooms remain local to each process.
- Redis outage is observable and recoverable.

## 3. Authentication and roles

### F-020 Signup — P0
- Email, password and name.
- Unique normalized email.
- Password hash.
- New public account role is `fan`.

### F-021 Login — P0
- Validate credentials.
- Return token and public user object.
- No password hash in response.

### F-022 Server-side authorization — P0
- Fan/admin roles.
- Admin-only simulation endpoint.
- Role cannot be escalated by client payload.
- Admin bootstrap is trusted and documented.

## 4. Predictions and leaderboard

### F-030 Over prediction — P0
- User predicts next over's total runs.
- Buckets: `0-5`, `6-10`, `11+`.
- One prediction per user per over.
- Server locks at over start.

### F-031 Prediction settlement — P0
- Actual over total includes innings runs from deliveries in that over, including extras.
- Correct bucket: 10 points.
- Adjacent bucket: 3 points.
- Non-adjacent: 0 points.
- Settlement occurs once.

### F-032 Leaderboard — P0
- Aggregate settled points.
- Rank descending by points.
- Stable tie-breaker.
- Do not expose email.

## 5. Fan chat

### F-040 Match chat — P0
- Authenticated fan sends text.
- Messages scoped to match.
- Persist before broadcast.
- Display user name and timestamp.

### F-041 Rate limiting — P0
- Maximum five accepted messages per user in rolling ten seconds.
- Shared across instances.
- Return 429 for rate limit.

### F-042 AI moderation — P0
- Check before persistence/broadcast.
- Block abusive content with HTTP 422.
- Do not treat ordinary team criticism as abuse.
- Provider failure behavior is explicit.

## 6. AI features

### F-050 Ball commentary — P0
- One line per ball.
- Generated from ball data only.
- Async and non-blocking.
- Persisted and broadcast as separate event.
- Deterministic fallback.
- One final commentary per ball.

### F-051 Ask the Match — P0
- User asks natural-language match question.
- Intent mapped to allowlist.
- Query stored facts using parameterized SQL.
- AI may phrase verified result.
- Refuse unsupported questions.
- Never execute arbitrary LLM SQL.

### F-052 Innings summary — P2
- Trigger after innings completion.
- Generate three highlights.
- Every fact references stored data.
- Store summary and source references.

## 7. UX and accessibility

### F-060 Responsive layout — P0
- Mobile-first.
- Works on common mobile, tablet and desktop widths.
- No horizontal overflow for core pages.

### F-061 Loading/empty/error states — P0
- Match loading.
- No matches.
- Network failure.
- WebSocket reconnecting.
- AI unavailable.
- Prediction locked.
- Chat moderation rejection.

### F-062 Accessibility — P0
- Semantic structure.
- Keyboard navigation.
- Visible focus.
- Accessible labels.
- Screen-reader-friendly status.
- Color contrast.
- Reduced motion support.

## 8. Bonus features

### F-070 Wicket push notifications — P2
- Ask user permission.
- Subscribe device/browser.
- Notify on wicket events.
- Avoid duplicate notifications.

### F-071 Offline PWA scorecard — P2
- Cache app shell.
- Store last known scorecard and limited recent history.
- Mark cached data as stale/offline.
- Sync when connection returns.

### F-072 Voice Ask the Match — P2
- Speech-to-text input.
- Reuse same grounded Ask API.
- Text-to-speech output.
- Provide text alternative.

## 9. Feature dependency map

- Match list depends on match API and match seed.
- Scoreboard depends on simulator, ball persistence and scoring.
- Ball feed depends on ball history and WebSocket.
- Reconnect depends on durable sequence and replay.
- Predictions depend on innings/over state and scoring.
- Leaderboard depends on settlement.
- Chat depends on auth, rate limiter, moderation and event publisher.
- Commentary depends on ball events and AI worker.
- Ask depends on stored match facts and allowlisted query layer.
- Multi-instance mode depends on Redis and outbox publisher.

## 10. Release priorities

Release 1 must complete every P0 feature. P1 multi-instance support should be implemented if the environment and time permit, but the architecture should not block it. P2 features should not be started until all P0 acceptance tests pass.
