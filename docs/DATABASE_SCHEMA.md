# Krikbuzz Live — Database Schema

**Database:** PostgreSQL  
**ORM:** SQLAlchemy 2.x  
**Migrations:** Alembic  
**Primary key strategy:** UUID for entities; integer `seq` for ordered match deliveries.

## 1. Design principles

- PostgreSQL is the source of truth for match state and history.
- Use foreign keys and database constraints for integrity.
- Store every delivery, including wides and no-balls, as a ball row.
- `seq` is a per-match event sequence, not the legal ball number.
- Store numeric cricket facts separately from generated commentary.
- Keep prediction submission and settlement auditable.
- Use UTC timestamps (`TIMESTAMPTZ`).
- Add indexes based on access patterns and verify them with query plans.

## 2. Entity relationship diagram

```mermaid
erDiagram
    USERS ||--o{ PREDICTIONS : submits
    USERS ||--o{ CHAT_MESSAGES : writes
    MATCHES ||--o{ BALLS : contains
    MATCHES ||--o{ PREDICTIONS : receives
    MATCHES ||--o{ CHAT_MESSAGES : contains
    MATCHES ||--o{ INNINGS : has
    INNINGS ||--o{ BALLS : contains
    MATCHES ||--o{ OUTBOX_EVENTS : emits
    BALLS ||--o| COMMENTARIES : receives

    USERS {
      uuid id PK
      varchar email UK
      varchar name
      text password_hash
      varchar role
      timestamptz created_at
    }
    MATCHES {
      varchar id PK
      varchar team_a
      varchar team_b
      varchar status
      int current_innings
      bigint last_seq
      timestamptz created_at
    }
    INNINGS {
      uuid id PK
      varchar match_id FK
      int innings_number
      int total_runs
      int wickets
      int legal_balls
    }
    BALLS {
      uuid id PK
      varchar match_id FK
      uuid innings_id FK
      bigint seq
      int over_number
      int delivery_in_over
      int runs_batter
      int extras
      int total_runs
      boolean is_legal
      boolean wicket
    }
    PREDICTIONS {
      uuid id PK
      uuid user_id FK
      varchar match_id FK
      int innings_number
      int over_number
      varchar bucket
      int points
    }
    CHAT_MESSAGES {
      uuid id PK
      varchar match_id FK
      uuid user_id FK
      text body
      varchar moderation_status
    }
    OUTBOX_EVENTS {
      uuid id PK
      varchar match_id FK
      bigint seq
      varchar event_type
      jsonb payload
      timestamptz published_at
    }
    COMMENTARIES {
      uuid id PK
      uuid ball_id FK
      text content
      varchar provider
    }
```

## 3. Tables

### 3.1 `users`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | UUID | PK | Generated server-side |
| `email` | CITEXT or VARCHAR(320) | UNIQUE, NOT NULL | Normalize case before insert |
| `name` | VARCHAR(80) | NOT NULL | Display name |
| `password_hash` | TEXT | NOT NULL | Argon2id encoded hash |
| `role` | VARCHAR(16) | NOT NULL, default `fan` | `fan` or `admin` |
| `is_active` | BOOLEAN | NOT NULL, default true | Account status |
| `created_at` | TIMESTAMPTZ | NOT NULL | UTC |
| `updated_at` | TIMESTAMPTZ | NOT NULL | UTC |

Checks:
- `role IN ('fan', 'admin')`
- `length(name) BETWEEN 1 AND 80`

Security:
- Public signup must not accept a role field.
- Do not return `password_hash` in API responses.

### 3.2 `matches`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | VARCHAR(64) | PK | Required demo ID is `demo` |
| `team_a` | VARCHAR(80) | NOT NULL | Display name |
| `team_b` | VARCHAR(80) | NOT NULL | Display name |
| `status` | VARCHAR(16) | NOT NULL | `scheduled`, `live`, `completed`, `paused` |
| `current_innings` | SMALLINT | NOT NULL, default 1 | Current innings |
| `last_seq` | BIGINT | NOT NULL, default 0 | Last committed delivery seq |
| `target` | INTEGER | NULL | Target in chase innings |
| `simulated` | BOOLEAN | NOT NULL, default true | Clearly marks demo data |
| `created_at` | TIMESTAMPTZ | NOT NULL | |
| `updated_at` | TIMESTAMPTZ | NOT NULL | |

Checks:
- `current_innings >= 1`
- `last_seq >= 0`
- `team_a <> team_b`

`last_seq` is updated in the same transaction that inserts a ball. A row lock or another atomic sequence allocator prevents two simulator workers allocating the same sequence.

### 3.3 `innings`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | UUID | PK | |
| `match_id` | VARCHAR(64) | FK matches.id | |
| `innings_number` | SMALLINT | NOT NULL | 1 or 2 for a standard match |
| `batting_team` | VARCHAR(80) | NOT NULL | |
| `bowling_team` | VARCHAR(80) | NOT NULL | |
| `total_runs` | INTEGER | NOT NULL, default 0 | Includes extras |
| `wickets` | SMALLINT | NOT NULL, default 0 | |
| `legal_balls` | INTEGER | NOT NULL, default 0 | |
| `status` | VARCHAR(16) | NOT NULL | `not_started`, `live`, `completed` |
| `started_at` | TIMESTAMPTZ | NULL | |
| `completed_at` | TIMESTAMPTZ | NULL | |

Constraints:
- `UNIQUE(match_id, innings_number)`
- `total_runs >= 0`
- `wickets BETWEEN 0 AND 10`
- `legal_balls >= 0`

### 3.4 `balls`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | UUID | PK | |
| `match_id` | VARCHAR(64) | FK matches.id | Denormalized for efficient match replay |
| `innings_id` | UUID | FK innings.id | |
| `seq` | BIGINT | NOT NULL | Per-match global sequence |
| `over_number` | SMALLINT | NOT NULL | 1-based over |
| `delivery_number` | SMALLINT | NOT NULL | Physical delivery index within over; may exceed six |
| `batter_id` | UUID | NULL | Optional player table reference in later version |
| `batter_name` | VARCHAR(80) | NOT NULL | Demo-friendly display snapshot |
| `bowler_name` | VARCHAR(80) | NOT NULL | |
| `runs_batter` | SMALLINT | NOT NULL, default 0 | |
| `extras` | SMALLINT | NOT NULL, default 0 | |
| `extra_type` | VARCHAR(16) | NULL | `wide`, `no_ball`, `bye`, `leg_bye`, `penalty` |
| `total_runs` | SMALLINT | NOT NULL | `runs_batter + extras` |
| `is_legal` | BOOLEAN | NOT NULL | Whether it advances legal-ball count |
| `wicket` | BOOLEAN | NOT NULL, default false | |
| `dismissal_type` | VARCHAR(24) | NULL | e.g. `bowled`, `caught`, `run_out`, `stumped` |
| `fielder_name` | VARCHAR(80) | NULL | Optional |
| `created_at` | TIMESTAMPTZ | NOT NULL | Commit/event time |

Constraints:
- `UNIQUE(match_id, seq)`
- `seq > 0`
- `over_number > 0`
- `delivery_number > 0`
- all run values non-negative
- `total_runs = runs_batter + extras`
- `wicket = false OR dismissal_type IS NOT NULL` (if all wickets are modeled with a dismissal type)

Indexes:
```sql
CREATE INDEX ix_balls_match_seq
  ON balls (match_id, seq);

CREATE INDEX ix_balls_match_innings_over
  ON balls (match_id, innings_id, over_number, delivery_number);

CREATE INDEX ix_balls_innings_batter
  ON balls (innings_id, batter_name);
```

Do not make `(match_id, over_number, delivery_number)` unique if the simulator uses delivery number to distinguish illegal deliveries; do define its semantics consistently.

### 3.5 `predictions`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | UUID | PK | |
| `user_id` | UUID | FK users.id | |
| `match_id` | VARCHAR(64) | FK matches.id | |
| `innings_number` | SMALLINT | NOT NULL | |
| `over_number` | SMALLINT | NOT NULL | Target over |
| `bucket` | VARCHAR(8) | NOT NULL | `0-5`, `6-10`, `11+` |
| `points` | SMALLINT | NOT NULL, default 0 | 0, 3 or 10 |
| `settled_at` | TIMESTAMPTZ | NULL | Null until over is complete |
| `created_at` | TIMESTAMPTZ | NOT NULL | |

Constraints:
- `UNIQUE(user_id, match_id, innings_number, over_number)`
- bucket check.
- points check: `points IN (0, 3, 10)`
- `over_number > 0`

Prediction lock state should be derived from innings progress under a transaction, not from client time. If an explicit prediction-window table is added, its state transition must be atomic with the first delivery of the over.

### 3.6 `chat_messages`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | UUID | PK | |
| `match_id` | VARCHAR(64) | FK matches.id | |
| `user_id` | UUID | FK users.id | |
| `body` | VARCHAR(500) | NOT NULL | Trimmed and validated |
| `moderation_status` | VARCHAR(16) | NOT NULL | `approved`, `rejected`, `review` |
| `moderation_reason` | VARCHAR(120) | NULL | Avoid storing sensitive model reasoning |
| `created_at` | TIMESTAMPTZ | NOT NULL | |

Indexes:
- `(match_id, created_at DESC)`
- `(user_id, created_at DESC)`

Rejected messages need not be persisted as chat content. If audit records are required, store a minimal moderation event with restricted retention.

### 3.7 `outbox_events`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | UUID | PK | Event ID |
| `match_id` | VARCHAR(64) | NOT NULL | |
| `event_seq` | BIGINT | NULL | Ball seq where applicable |
| `event_type` | VARCHAR(32) | NOT NULL | `ball`, `chat_message`, etc. |
| `payload` | JSONB | NOT NULL | Versioned event envelope |
| `created_at` | TIMESTAMPTZ | NOT NULL | |
| `published_at` | TIMESTAMPTZ | NULL | |
| `attempts` | INTEGER | NOT NULL, default 0 | |
| `last_error` | TEXT | NULL | Redact secrets |

Indexes:
```sql
CREATE INDEX ix_outbox_unpublished
ON outbox_events (created_at)
WHERE published_at IS NULL;

CREATE INDEX ix_outbox_match_seq
ON outbox_events (match_id, event_seq);
```

### 3.8 `ball_commentaries`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | UUID | PK | |
| `ball_id` | UUID | FK balls.id, UNIQUE | One final commentary per ball |
| `content` | VARCHAR(240) | NOT NULL | |
| `provider` | VARCHAR(40) | NOT NULL | |
| `model` | VARCHAR(80) | NULL | |
| `status` | VARCHAR(16) | NOT NULL | `generated`, `fallback`, `failed` |
| `created_at` | TIMESTAMPTZ | NOT NULL | |

### 3.9 Optional future tables
- `players`: normalized player identities.
- `teams`: team metadata.
- `innings_summaries`: generated highlights with source references.
- `refresh_tokens` or `sessions`: revocable sessions.
- `admin_audit_logs`: administrative actions.
- `simulator_leases`: worker ownership/heartbeat.

## 4. Score calculation rules

For every delivery:
- `total_runs = runs_batter + extras`.
- Add `total_runs` to innings total.
- Increment `legal_balls` only when `is_legal = true`.
- Increment wickets only for valid wicket events according to supported dismissal rules.
- A wide or no-ball normally does not increment legal balls.
- A bye or leg-bye can be legal and adds to extras.
- A no-ball can also include batter runs; model extras and batter runs separately.

Overs display:
- `completed_overs = legal_balls // 6`
- `balls_in_over = legal_balls % 6`
- Display `completed_overs.balls_in_over`, e.g. 17.3.

Run rate:
- `total_runs / (legal_balls / 6)`
- If `legal_balls == 0`, return `0.00` or null by API contract; choose one and document it.

## 5. Transaction boundaries

### Ball creation
In one transaction:
- lock match/sequence allocator,
- validate delivery,
- allocate sequence,
- insert ball,
- update innings and match snapshot,
- insert outbox event,
- commit.

### Prediction submission
In one transaction:
- lock/validate innings or prediction window,
- verify over not started,
- insert prediction,
- unique constraint protects duplicate attempts.

### Prediction settlement
In one transaction:
- lock target over settlement state,
- calculate over runs from persisted balls,
- determine actual bucket,
- update all unsettled predictions for that over,
- mark settlement complete.
A separate `over_settlements` table with a unique key `(match_id, innings_number, over_number)` is recommended to make settlement explicitly idempotent.

### Chat
- rate-limit check,
- moderation,
- insert approved message,
- insert outbox event,
- commit.
Only then broadcast.

## 6. Migration and data retention

- Use Alembic for all schema changes.
- Never rely on `create_all()` as the production migration strategy.
- Keep demo match records reproducible through a seed command.
- Define retention for chat and AI logs.
- Ball history should remain durable for replay and evaluation.
- Consider partitioning very large event/ball tables only after measuring growth and query performance.

## 7. Seed data

A seed command should:
- create `demo` match if absent,
- create innings 1,
- create an initial admin from environment-provided bootstrap credentials only,
- never hardcode a production password,
- be idempotent.
