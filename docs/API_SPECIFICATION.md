# Krikbuzz Live — API Specification

**Base path:** `/api`  
**Transport:** HTTPS for REST; WSS for WebSocket in production  
**Content type:** `application/json`  
**Authentication:** `Authorization: Bearer <access_token>` for protected HTTP routes

## 1. General conventions

- JSON field names use `snake_case`.
- Timestamps are ISO 8601 UTC strings.
- IDs are opaque strings/UUIDs.
- `seq` is an integer, scoped to a match.
- All write endpoints validate input on the server.
- Do not return password hashes, signing secrets or provider keys.
- Error responses use FastAPI-style `detail` or a consistent documented error envelope. Keep the exact required status codes.

Recommended error envelope:
```json
{
  "detail": "Human-readable error",
  "code": "PREDICTION_LOCKED"
}
```

## 2. Health

### `GET /api/health`
Authentication: none.

Response `200`:
```json
{ "status": "ok" }
```

This endpoint should be a lightweight process-health check. Add a separate readiness endpoint if database/Redis dependency health is needed.

## 3. Authentication

### `POST /api/auth/signup`
Authentication: none.

Request:
```json
{
  "email": "fan@example.com",
  "password": "StrongPassword123!",
  "name": "Rohit"
}
```

Validation:
- email must be valid and normalized.
- password must satisfy configured length/security policy.
- name must be 1–80 characters after trimming.
- role is not accepted from public input; server assigns `fan`.

Response `201`:
```json
{
  "token": "<access-token>",
  "user": {
    "id": "uuid",
    "name": "Rohit",
    "email": "fan@example.com",
    "role": "fan"
  }
}
```

Errors:
- `409` email already registered.
- `422` invalid fields.

### `POST /api/auth/login`
Request:
```json
{
  "email": "fan@example.com",
  "password": "StrongPassword123!"
}
```

Response `200`: same `{token, user}` shape as signup.

Errors:
- `401` invalid credentials.
- `403` inactive account.

Token policy:
- Short-lived access token.
- Signing algorithm explicitly configured.
- Validate issuer/audience/expiry.
- Use refresh/session revocation if long-lived sessions are required.
- Store signing secret outside source control.

## 4. Matches

### `GET /api/matches`
Authentication: public read is acceptable for demo; deployment may require auth.

Response `200`:
```json
{
  "matches": [
    {
      "id": "demo",
      "team_a": "India",
      "team_b": "Australia",
      "status": "live",
      "current_innings": 1,
      "total_runs": 156,
      "wickets": 3,
      "legal_balls": 110,
      "overs": "18.2",
      "run_rate": 8.51,
      "last_seq": 42,
      "simulated": true
    }
  ]
}
```

The values above are illustrative. API responses must come from database state.

### `GET /api/matches/{id}`
Recommended additional endpoint for a match snapshot.

Response `200`:
```json
{
  "id": "demo",
  "team_a": "India",
  "team_b": "Australia",
  "status": "live",
  "current_innings": 1,
  "total_runs": 156,
  "wickets": 3,
  "legal_balls": 110,
  "overs": "18.2",
  "run_rate": 8.51,
  "last_seq": 42
}
```

Errors: `404` unknown match.

## 5. Ball history

### `GET /api/matches/{id}/balls?since=<seq>`
Authentication: public read is acceptable for demo.

Contract response:
```json
{
  "balls": [
    {
      "type": "ball",
      "match_id": "demo",
      "seq": 43,
      "innings": 1,
      "over_number": 19,
      "delivery_number": 1,
      "runs_batter": 4,
      "extras": 0,
      "total_runs": 4,
      "is_legal": true,
      "wicket": false,
      "commentary": null,
      "created_at": "2026-12-26T10:00:00Z"
    }
  ]
}
```

Rules:
- Return every committed delivery where `seq > since`.
- Sort ascending by `seq`.
- Include illegal deliveries.
- `since` defaults to `0`.
- Reject negative or malformed values with `422`.
- If pagination is added, it must not violate the required replay semantics. For large gaps, use a cursor/limit protocol while preserving all pages.

Errors: `404` unknown match.

## 6. WebSocket

### `/ws?matchId=<id>&since=<seq>`
Transport: WebSocket upgrade.

Authentication:
- Prefer secure cookie or short-lived single-use connection ticket.
- If unauthenticated read access is allowed, document that the match feed is public.
- Validate browser Origin.
- Do not place a long-lived JWT in the URL.

Client query:
- `matchId`: required match ID.
- `since`: optional last contiguous sequence, default `0`.

Ball message:
```json
{
  "type": "ball",
  "match_id": "demo",
  "seq": 43,
  "innings": 1,
  "over_number": 19,
  "delivery_number": 1,
  "runs_batter": 4,
  "extras": 0,
  "total_runs": 4,
  "is_legal": true,
  "wicket": false,
  "score": {
    "runs": 160,
    "wickets": 3,
    "legal_balls": 111,
    "overs": "18.3",
    "run_rate": 8.65
  }
}
```

Other message types:
```json
{
  "type": "commentary",
  "match_id": "demo",
  "seq": 43,
  "text": "A crisp drive races away for four."
}
```

```json
{
  "type": "chat_message",
  "message": {
    "id": "uuid",
    "user": { "id": "uuid", "name": "Rohit" },
    "text": "What a shot!",
    "created_at": "2026-12-26T10:00:00Z"
  }
}
```

Ordering contract:
- Replay all `seq > since` before later live events.
- Send in ascending sequence order.
- A client can receive duplicates after reconnect; deduplicate by `(match_id, seq)`.
- If a sequence gap is detected, client requests repair using the ball-history endpoint or reconnects from last contiguous sequence.

Close codes should be documented, e.g. policy violation, unknown match, authentication failure and server restart.

## 7. Predictions

### `POST /api/matches/{id}/predictions`
Authentication: fan or admin (if admin participation is allowed; otherwise fan only).

Request:
```json
{
  "innings": 1,
  "over": 19,
  "bucket": "6-10"
}
```

Allowed bucket values: `0-5`, `6-10`, `11+`.

Response `201`:
```json
{
  "id": "uuid",
  "match_id": "demo",
  "innings": 1,
  "over": 19,
  "bucket": "6-10",
  "points": null,
  "status": "submitted"
}
```

Validation:
- User comes from token, never request body.
- Target over must be the next eligible over.
- Target over must not have started.
- One prediction per user/match/innings/over.
- Database uniqueness is authoritative.

Errors:
- `401` unauthenticated.
- `403` unauthorized role.
- `404` match not found.
- `409` already predicted or prediction locked.
- `422` invalid bucket/innings/over.

## 8. Leaderboard

### `GET /api/matches/{id}/leaderboard`
Response `200`:
```json
{
  "match_id": "demo",
  "leaderboard": [
    {
      "rank": 1,
      "user_id": "uuid",
      "name": "Rohit",
      "points": 120,
      "correct_predictions": 8
    }
  ]
}
```

Sort:
1. points descending,
2. correct predictions descending,
3. stable tie-breaker such as earliest achievement timestamp or user ID.

Only settled predictions contribute points. Do not expose private email addresses.

## 9. Chat

### `POST /api/matches/{id}/chat`
Authentication: required.

Request:
```json
{ "text": "Great over!" }
```

Validation:
- Trim whitespace.
- Reject empty messages.
- Maximum 500 characters.
- Apply five accepted messages per rolling ten seconds per user.
- Moderate before persistence and broadcast.

Response `201`:
```json
{
  "message": {
    "id": "uuid",
    "match_id": "demo",
    "user": { "id": "uuid", "name": "Rohit" },
    "text": "Great over!",
    "created_at": "2026-12-26T10:00:00Z"
  }
}
```

Errors:
- `401` missing/invalid token.
- `404` match not found.
- `422` rejected by moderation or invalid message.
- `429` rate limit exceeded; include `Retry-After` when practical.

The assignment explicitly expects HTTP 422 for abusive content. Keep rate-limit errors separate as `429`.

## 10. Ask the match

### `POST /api/matches/{id}/ask`
Authentication: required or public read if product policy permits; choose and document consistently.

Request:
```json
{ "question": "Who is the top scorer?" }
```

Response `200`:
```json
{
  "answer": "The current top scorer is Player A with 54 runs."
}
```

Unsupported question response `200` with refusal text:
```json
{
  "answer": "I don't have enough stored match data to answer that question."
}
```

Errors:
- `404` match not found.
- `422` empty/oversized question.
- `429` AI request rate limit.

The answer must be generated from verified query results. The model must not create statistics or execute arbitrary SQL.

## 11. Admin simulation

### `POST /api/matches/{id}/simulate`
Authentication: admin only.

Request:
```json
{
  "action": "status"
}
```

Recommended actions:
- `status`
- `pause`
- `resume`

If a manual single-ball action is implemented, it must be idempotent and must not bypass simulator sequence allocation.

Response example:
```json
{
  "match_id": "demo",
  "simulator": "running",
  "last_seq": 43
}
```

Errors:
- `401` unauthenticated.
- `403` non-admin.
- `404` unknown match.
- `409` invalid state transition.

The simulator must start automatically for `demo` in the deployed environment; this endpoint is an admin control, not the only way to start the match.

## 12. Status-code summary

| Status | Meaning |
|---|---|
| 200 | Successful read/action |
| 201 | Resource created |
| 401 | Missing or invalid authentication |
| 403 | Authenticated but forbidden |
| 404 | Resource not found |
| 409 | Conflict, duplicate or locked operation |
| 422 | Invalid input or moderation rejection |
| 429 | Rate limit exceeded |
| 500 | Unexpected server error |
| 503 | Required dependency temporarily unavailable |

## 13. Contract compatibility checklist

- `GET /api/health` returns exactly `{ "status": "ok" }`.
- Signup/login return `token` and `user`.
- `GET /api/matches` exists.
- Ball history returns `{ "balls": [...] }`.
- Each ball has increasing integer `seq`.
- WebSocket path and query names match exactly.
- Ball WebSocket messages include `type: "ball"` and `seq`.
- Prediction request accepts `innings`, `over`, `bucket`.
- Leaderboard route exists.
- Chat request accepts `{ "text": "..." }`.
- Ask request accepts `{ "question": "..." }` and returns `{ "answer": "..." }`.
- Simulation route is admin-only.
