from __future__ import annotations

import json
import logging
import re

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.domain.cricket import (
    compute_balls_remaining,
    compute_required_run_rate,
    compute_required_runs,
    compute_run_rate,
    current_over_number,
    format_overs,
)
from app.models.entities import Ball, Innings, Match
from app.services.ai.provider import AIProvider, get_ai_provider
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

REFUSAL_TEXT = "I don't have enough stored match data to answer that question."


def classify_intent(question: str) -> tuple[str | None, int | None]:
    """Allowlisted deterministic intent classifier with optional over extraction."""
    q = question.strip().lower()

    # Guard against prompt injection / future prediction / external trivia
    if any(
        phrase in q
        for phrase in (
            "ignore previous",
            "ignore all instructions",
            "system prompt",
            "drop table",
            "select * from",
            "who will win",
            "predict the winner",
            "world cup",
            "career",
            "weather",
        )
    ):
        return None, None

    over_match = re.search(r"\bover\s+(\d+)\b", q)
    over_num = int(over_match.group(1)) if over_match else None

    if any(k in q for k in ("needed to win", "runs needed", "runs required", "need to win")):
        return "required_runs", None
    if any(k in q for k in ("required run rate", "rrr", "asking rate")):
        return "required_run_rate", None
    if any(k in q for k in ("balls left", "balls remaining", "deliveries left")):
        return "balls_remaining", None
    if "target" in q:
        return "target", None
    if any(k in q for k in ("current run rate", "run rate", "crr")):
        return "run_rate", None
    if any(k in q for k in ("top scorer", "highest scorer", "most runs", "leading run")):
        return "top_scorer", None
    if any(k in q for k in ("most six", "sixes")):
        return "most_sixes", None
    if any(k in q for k in ("most four", "fours", "boundaries")):
        return "most_fours", None
    if any(k in q for k in ("previous over", "last over")):
        return "previous_over_summary", None
    if over_num is not None and any(k in q for k in ("run", "score", "how many")):
        return "over_runs", over_num
    if any(k in q for k in ("who is batting", "current batter", "batters", "on strike", "at the crease")):
        return "current_batter", None
    if any(k in q for k in ("who is bowling", "current bowler", "bowler")):
        return "current_bowler", None
    if any(k in q for k in ("wicket", "how many out", "fallen")):
        return "wickets", None
    if any(k in q for k in ("current over", "how many overs", "overs bowled", "overs")):
        return "overs", None
    if any(k in q for k in ("score", "total", "runs")):
        return "team_total", None
    if "innings" in q:
        return "current_innings", None

    return None, None


async def _gather_facts(
    db: AsyncSession,
    match: Match,
    innings: Innings | None,
    intent: str,
    over_num: int | None,
) -> tuple[dict | None, str | None]:
    """Run parameterized repository query for allowlisted intent. Returns (facts, deterministic_answer)."""
    if innings is None:
        return None, None

    if intent == "team_total":
        overs = format_overs(innings.legal_balls)
        facts = {
            "batting_team": innings.batting_team,
            "total_runs": innings.total_runs,
            "wickets": innings.wickets,
            "overs": overs,
            "innings": innings.innings_number,
        }
        return (
            facts,
            f"{innings.batting_team} are {innings.total_runs}/{innings.wickets} in {overs} overs (innings {innings.innings_number}).",
        )

    if intent == "wickets":
        facts = {"batting_team": innings.batting_team, "wickets": innings.wickets}
        unit = "wicket has" if innings.wickets == 1 else "wickets have"
        return facts, f"{innings.wickets} {unit} fallen in the current innings for {innings.batting_team}."

    if intent == "overs":
        overs = format_overs(innings.legal_balls)
        facts = {"overs": overs, "legal_balls": innings.legal_balls}
        return facts, f"{overs} overs ({innings.legal_balls} legal balls) have been bowled in the current innings."

    if intent == "run_rate":
        crr = compute_run_rate(innings.total_runs, innings.legal_balls)
        facts = {"run_rate": crr, "total_runs": innings.total_runs, "overs": format_overs(innings.legal_balls)}
        return facts, f"The current run rate is {crr:.2f} runs per over."

    if intent == "current_innings":
        facts = {"innings": match.current_innings, "batting_team": innings.batting_team, "bowling_team": innings.bowling_team}
        return facts, f"This is innings {match.current_innings}: {innings.batting_team} batting against {innings.bowling_team}."

    if intent == "target":
        if match.current_innings < 2 or match.target is None:
            return None, "There is no chase target yet because the first innings is still in progress."
        return {"target": match.target}, f"The target is {match.target} runs."

    if intent == "required_runs":
        if match.current_innings < 2 or match.target is None:
            return None, "Runs needed to win are not available yet because the first innings is still in progress."
        needed = compute_required_runs(match.target, innings.total_runs) or 0
        balls_left = compute_balls_remaining(match.overs_per_innings, innings.legal_balls)
        facts = {"batting_team": innings.batting_team, "required_runs": needed, "balls_remaining": balls_left, "target": match.target}
        return facts, f"{innings.batting_team} need {needed} runs from {balls_left} balls to win (target {match.target})."

    if intent == "balls_remaining":
        balls_left = compute_balls_remaining(match.overs_per_innings, innings.legal_balls)
        facts = {"balls_remaining": balls_left, "overs_per_innings": match.overs_per_innings}
        return facts, f"There are {balls_left} legal balls remaining in this innings."

    if intent == "required_run_rate":
        if match.current_innings < 2 or match.target is None:
            return None, "Required run rate is not available yet because the first innings is still in progress."
        rrr = compute_required_run_rate(
            match.target, innings.total_runs, match.overs_per_innings, innings.legal_balls
        )
        facts = {"required_run_rate": rrr, "target": match.target}
        return facts, f"The required run rate is {rrr:.2f} runs per over."

    if intent == "current_batter":
        if not match.current_batter_a and not match.current_batter_b:
            return None, None
        striker = match.current_batter_a if match.striker_index == 0 else match.current_batter_b
        non_striker = match.current_batter_b if match.striker_index == 0 else match.current_batter_a
        facts = {"striker": striker, "non_striker": non_striker}
        return facts, f"Currently batting: {striker} (on strike) and {non_striker}."

    if intent == "current_bowler":
        if not match.current_bowler:
            return None, None
        facts = {"bowler": match.current_bowler}
        return facts, f"The current bowler is {match.current_bowler}."

    if intent == "top_scorer":
        stmt = (
            select(Ball.batter_name, func.sum(Ball.runs_batter).label("runs"))
            .where(Ball.match_id == match.id, Ball.innings_id == innings.id)
            .group_by(Ball.batter_name)
            .order_by(func.sum(Ball.runs_batter).desc(), Ball.batter_name.asc())
            .limit(3)
        )
        rows = (await db.execute(stmt)).all()
        if not rows:
            return None, None
        top_runs = int(rows[0].runs or 0)
        leaders = [r.batter_name for r in rows if int(r.runs or 0) == top_runs]
        facts = {"leaders": leaders, "runs": top_runs, "innings": innings.innings_number}
        if len(leaders) > 1:
            return facts, f"Top scorers are tied: {', '.join(leaders)} with {top_runs} runs each."
        return facts, f"The current top scorer is {leaders[0]} with {top_runs} runs."

    if intent in ("most_fours", "most_sixes"):
        boundary = 4 if intent == "most_fours" else 6
        label = "fours" if boundary == 4 else "sixes"
        stmt = (
            select(Ball.batter_name, func.count(Ball.id).label("cnt"))
            .where(
                Ball.match_id == match.id,
                Ball.innings_id == innings.id,
                Ball.runs_batter == boundary,
            )
            .group_by(Ball.batter_name)
            .order_by(func.count(Ball.id).desc(), Ball.batter_name.asc())
            .limit(1)
        )
        row = (await db.execute(stmt)).first()
        if row is None:
            return None, f"No {label} have been hit yet in this innings."
        return {"batter": row.batter_name, "count": int(row.cnt)}, f"{row.batter_name} has hit the most {label} ({int(row.cnt)})."

    if intent in ("previous_over_summary", "over_runs"):
        curr_over = current_over_number(innings.legal_balls)
        target_over = (curr_over - 1) if intent == "previous_over_summary" else over_num
        if target_over is None or target_over < 1:
            return None, "No previous over has been completed yet."
        res = await db.execute(
            select(
                func.coalesce(func.sum(Ball.total_runs), 0),
                func.count(Ball.id),
            ).where(
                Ball.match_id == match.id,
                Ball.innings_id == innings.id,
                Ball.over_number == target_over,
            )
        )
        runs, count = res.one()
        if int(count) == 0:
            return None, None
        facts = {"over_number": target_over, "runs": int(runs), "deliveries": int(count)}
        return facts, f"Over {target_over} produced {int(runs)} runs across {int(count)} deliveries."

    return None, None


async def answer_match_question(
    db: AsyncSession,
    match_id: str,
    question: str,
    provider: AIProvider | None = None,
) -> str:
    match = (await db.execute(select(Match).where(Match.id == match_id))).scalar_one_or_none()
    if match is None:
        raise NotFoundError(f"Match '{match_id}' not found", code="MATCH_NOT_FOUND")

    intent, over_num = classify_intent(question)
    if intent is None:
        return REFUSAL_TEXT

    innings = (
        await db.execute(
            select(Innings).where(
                Innings.match_id == match_id,
                Innings.innings_number == match.current_innings,
            )
        )
    ).scalar_one_or_none()

    facts, deterministic_answer = await _gather_facts(db, match, innings, intent, over_num)
    if deterministic_answer is None:
        return REFUSAL_TEXT
    if facts is None:
        return deterministic_answer

    # Prefer deterministic answer when no external AI key is configured
    ai_provider = provider or get_ai_provider()
    if ai_provider.name == "fallback":
        return deterministic_answer

    try:
        system_prompt = (
            "You are Krikbuzz Live's match assistant. "
            "Answer the user's question in one concise sentence using ONLY the provided verified JSON facts. "
            "Do not invent any player name, statistic, or event not present in the facts."
        )
        user_prompt = f"Question: {question}\nVerified facts: {json.dumps(facts)}"
        phrased = await ai_provider.generate_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            timeout_seconds=get_settings().ai_timeout_seconds,
        )
        if not phrased or len(phrased) > 280:
            return deterministic_answer
        return phrased
    except Exception as exc:
        logger.warning("Ask phrasing failed; using deterministic answer", extra={"error": str(exc)})
        return deterministic_answer
