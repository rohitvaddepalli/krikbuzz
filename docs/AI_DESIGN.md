# Krikbuzz Live — AI Design

## 1. Purpose

AI supports three user-facing capabilities:
1. One concise commentary line for each ball.
2. Ask the Match: grounded answers to match questions.
3. Fan-chat moderation.

An optional fourth capability generates three innings highlights after an innings ends.

AI is an enhancement, not a dependency for core scoring or live delivery. The match must continue if the model provider is slow, unavailable, rate-limited or returns invalid output.

## 2. Design principles

- **Grounding:** facts come from stored match data, not model memory.
- **Minimal context:** send only the data needed for the task.
- **No arbitrary tools:** LLM cannot execute arbitrary SQL, mutate scores or call admin APIs.
- **Asynchronous commentary:** never block ball persistence or broadcast.
- **Validate output:** enforce schema, length and allowed content.
- **Fallbacks:** deterministic response when provider fails.
- **Provider abstraction:** provider/model configured through environment variables.
- **Cost control:** one commentary generation per ball, caching and request limits.

## 3. Provider abstraction

Define an interface such as:
```python
class LLMProvider:
    async def generate_text(self, *, system: str, user: str,
                            timeout_seconds: float) -> str: ...
    async def moderate(self, *, text: str) -> "ModerationResult": ...
```

Implement a Gemini adapter first. Keep model name, API key and generation settings in environment configuration. Do not hardcode credentials.

Provider configuration:
- `AI_PROVIDER=gemini`
- `AI_MODEL=<configured-model>`
- `AI_API_KEY=<secret>`
- `AI_TIMEOUT_SECONDS=5`
- `AI_MAX_CONCURRENCY=<bounded integer>`

Use the provider's current official API documentation when implementing SDK calls; model names and SDK details change over time.

## 4. Ball commentary

### 4.1 Event flow
1. Simulator creates a delivery.
2. Ball transaction commits.
3. Ball event is made available to WebSocket delivery immediately.
4. Commentary job is added to durable work queue/outbox.
5. Worker loads the committed ball facts.
6. Worker invokes the model.
7. Output is validated and stored.
8. `commentary` event is broadcast.

### 4.2 Prompt contract

System instruction:
```text
You are a concise cricket commentator.
Write exactly one short sentence using only the supplied structured delivery facts.
Do not infer player intent, crowd reaction, match pressure, player history,
career statistics, or future outcomes unless explicitly supplied.
Do not invent a name, score, boundary, wicket, or event.
If the supplied facts are insufficient for natural commentary, return a
neutral factual sentence.
Return plain text only, maximum 180 characters.
```

Input example:
```json
{
  "batter": "Player A",
  "bowler": "Player B",
  "runs_batter": 4,
  "extras": 0,
  "total_runs": 4,
  "extra_type": null,
  "is_legal": true,
  "wicket": false,
  "dismissal_type": null
}
```

### 4.3 Output validation
- Trim whitespace.
- Reject empty output.
- Reject output longer than configured maximum.
- Reject structured data when plain text is expected.
- Do not trust the model to preserve factual details; validate any named entities/numbers against supplied facts if the output includes them.
- Store provider, model, status and generation timestamp.
- Unique `ball_id` prevents duplicate final commentary.

### 4.4 Fallback
Examples:
- Four: `FOUR! The delivery produces four runs.`
- Six: `SIX! The delivery produces six runs.`
- Wicket: `WICKET! A wicket falls on this delivery.`
- Dot: `No run from the delivery.`
- Other: `The delivery adds <total_runs> run(s).`

Fallback must use deterministic fields only. Do not invent shot type or player intent.

### 4.5 Latency and retries
- Commentary queue is separate from ball event queue.
- Use bounded concurrency.
- Apply provider timeout.
- Retry transient errors with exponential backoff and jitter.
- Stop retrying after a small configured maximum.
- Preserve a fallback commentary so every ball can eventually display a line.
- A delayed AI result may arrive after later balls; associate it with the original `seq` and do not reorder the ball feed.

## 5. Ask the Match

### 5.1 Safe architecture

```mermaid
flowchart TD
    Q[User question] --> V[Validate length and match]
    V --> I[Intent classification]
    I --> A{Intent allowlisted?}
    A -- No --> R[Refuse: data not available]
    A -- Yes --> SQL[Parameterized repository query]
    SQL --> F{Sufficient facts?}
    F -- No --> R
    F -- Yes --> C[Verified fact object]
    C --> L[LLM phrasing or deterministic template]
    L --> O[Answer with grounded facts]
```

The LLM may classify intent or phrase a result. It must not invent SQL or receive unrestricted database credentials.

### 5.2 Supported intent registry

Initial allowlist:
- `top_scorer`
- `top_scorers`
- `team_total`
- `wickets`
- `overs`
- `run_rate`
- `current_innings`
- `current_batter`
- `current_bowler` (only if current player state is reliably stored)
- `most_fours`
- `most_sixes`
- `previous_over_summary`
- `over_runs`
- `wicket_count`

For any question outside supported data or ambiguous scope, ask a clarifying question or refuse. Do not guess.

### 5.3 Query layer

Each intent maps to a reviewed repository function with parameterized SQL. Example top scorer:
```sql
SELECT batter_name, SUM(runs_batter) AS runs
FROM balls
WHERE match_id = :match_id
  AND innings_id = :innings_id
GROUP BY batter_name
ORDER BY runs DESC, batter_name ASC
LIMIT 1;
```

Important:
- Batter runs exclude extras.
- Team total includes extras.
- Boundary counts require explicit batter-run conditions.
- Current batter/bowler cannot be answered reliably unless active player state is persisted.
- Previous-over summary must use legal-ball/over assignment rules and include extras correctly.

### 5.4 Verified fact object

Example:
```json
{
  "intent": "top_scorer",
  "match_id": "demo",
  "innings": 1,
  "facts": {
    "batter": "Player A",
    "runs": 54
  },
  "source": {
    "table": "balls",
    "as_of_seq": 82
  },
  "sufficient": true
}
```

Pass only this fact object to the response generator. The generated answer should preserve the values. A deterministic template is preferred for simple numeric questions.

### 5.5 Refusal behavior
Return a direct refusal when:
- intent is unsupported,
- the required innings/player data is missing,
- data is incomplete or inconsistent,
- query returns no result,
- model output adds unsupported values,
- the question asks for future outcomes or external facts not held by the system.

Example:
`I don't have enough stored match data to answer that question.`

### 5.6 Hallucination controls
- Use a strict intent allowlist.
- Use parameterized repository queries.
- Never execute model-generated SQL.
- Provide the LLM only verified facts.
- For numeric responses, use deterministic templates where possible.
- Validate numeric tokens and names against fact payload.
- Store an audit record of intent, query version and source sequence without storing unnecessary personal data.
- Test unsupported questions and prompt-injection attempts.

## 6. Chat moderation

### 6.1 Pipeline
1. Authenticate user.
2. Validate message length and encoding.
3. Apply rate limit.
4. Apply deterministic policy checks.
5. Call moderation provider with timeout.
6. Interpret result using explicit policy thresholds.
7. If approved, persist and publish.
8. If rejected, return HTTP 422.

### 6.2 Moderation prompt/policy
The moderation component should classify content for:
- targeted harassment,
- threats or encouragement of violence,
- hateful abuse,
- severe personal attacks,
- sexual exploitation or other prohibited content under the product policy.

Do not block ordinary cricket rivalry, criticism of a team or non-abusive disagreement merely because it is negative.

### 6.3 Failure policy
Recommended fail-closed behavior for clearly high-risk or abusive content. For provider outage:
- apply deterministic filters,
- either temporarily reject new chat with `503` or queue messages for delayed moderation,
- never silently broadcast unmoderated content if the product promises AI moderation.

### 6.4 Privacy
Send only the message text and necessary context to the provider. Do not send email, password, JWT, IP address or full user profile. Document provider retention and privacy settings.

## 7. Innings summary (optional)

At innings completion:
- derive score, top batters, wickets and notable overs from database;
- select three highlights using deterministic rules;
- optionally ask LLM to phrase those highlights;
- store source sequence/range for each highlight;
- validate every number/name against source facts.

Do not generate a summary before innings state is marked complete.

## 8. Evaluation and test cases

Commentary:
- four, six, dot, wicket, wide, no-ball, bye and leg-bye.
- provider timeout and malformed response.
- AI worker restart and duplicate job.
- output must not add unsupported statistics.

Ask:
- known top scorer.
- tie for top scorer.
- no balls yet.
- unsupported question.
- prompt injection requesting fabricated stats.
- question about current bowler when no bowler state exists.
- innings boundary.

Moderation:
- ordinary fan message.
- abusive message.
- spam burst.
- provider timeout.
- malformed moderation response.
- safe criticism of a team.
