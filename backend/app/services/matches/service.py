from __future__ import annotations

import logging
import random
import uuid
from datetime import UTC, datetime, timedelta

from app.core.errors import NotFoundError
from app.db.base import utc_now
from app.domain.cricket import (
    DeliverySpec,
    apply_over_completion_rotation,
    build_fallback_commentary,
    compute_balls_remaining,
    compute_required_run_rate,
    compute_required_runs,
    compute_run_rate,
    current_over_number,
    delivery_token,
    format_overs,
    is_innings_complete,
    next_lineup_pair,
    sample_delivery,
    should_rotate_strike,
)
from app.domain.predictions import bucket_for_runs, calculate_prediction_points
from app.models.entities import (
    Ball,
    BallCommentary,
    Innings,
    Match,
    OutboxEvent,
    OverSettlement,
    Prediction,
    SimulatorLease,
)
from app.schemas.matches import (
    BallEventResponse,
    MatchSummary,
    ScoreSnapshot,
    SimulateResponse,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def _get_active_innings(db: AsyncSession, match: Match) -> Innings | None:
    res = await db.execute(
        select(Innings).where(
            Innings.match_id == match.id,
            Innings.innings_number == match.current_innings,
        )
    )
    return res.scalar_one_or_none()


def build_match_summary(match: Match, innings: Innings | None) -> MatchSummary:
    total_runs = innings.total_runs if innings else 0
    wickets = innings.wickets if innings else 0
    legal_balls = innings.legal_balls if innings else 0
    batting_team = innings.batting_team if innings else match.team_a
    bowling_team = innings.bowling_team if innings else match.team_b
    overs_str = format_overs(legal_balls)
    run_rate = compute_run_rate(total_runs, legal_balls)

    target = match.target if match.current_innings == 2 else None
    req_runs = compute_required_runs(target, total_runs)
    balls_left = compute_balls_remaining(match.overs_per_innings, legal_balls)
    req_rr = compute_required_run_rate(
        target, total_runs, match.overs_per_innings, legal_balls
    )

    return MatchSummary(
        id=match.id,
        title=match.title,
        team_a=match.team_a,
        team_b=match.team_b,
        batting_team=batting_team,
        bowling_team=bowling_team,
        status=match.status,
        current_innings=match.current_innings,
        overs_per_innings=match.overs_per_innings,
        total_runs=total_runs,
        wickets=wickets,
        legal_balls=legal_balls,
        overs=overs_str,
        run_rate=run_rate,
        target=target,
        required_runs=req_runs,
        balls_remaining=balls_left,
        required_run_rate=req_rr,
        current_batter_a=match.current_batter_a,
        current_batter_b=match.current_batter_b,
        striker_index=match.striker_index,
        current_bowler=match.current_bowler,
        result_summary=match.result_summary,
        last_seq=match.last_seq,
        cycle_number=match.cycle_number,
        simulated=match.simulated,
        updated_at=match.updated_at,
    )


async def list_matches(db: AsyncSession) -> list[MatchSummary]:
    res = await db.execute(select(Match).order_by(Match.created_at.asc()))
    matches = res.scalars().all()
    summaries: list[MatchSummary] = []
    for m in matches:
        inn = await _get_active_innings(db, m)
        summaries.append(build_match_summary(m, inn))
    return summaries


async def get_match_summary(db: AsyncSession, match_id: str) -> MatchSummary:
    res = await db.execute(select(Match).where(Match.id == match_id))
    match = res.scalar_one_or_none()
    if match is None:
        raise NotFoundError(f"Match '{match_id}' not found", code="MATCH_NOT_FOUND")
    inn = await _get_active_innings(db, match)
    return build_match_summary(match, inn)


def ball_to_response(ball: Ball, commentary: str | None = None) -> BallEventResponse:
    return BallEventResponse(
        type="ball",
        match_id=ball.match_id,
        seq=ball.seq,
        innings=ball.innings_number,
        over_number=ball.over_number,
        delivery_number=ball.delivery_number,
        batter_name=ball.batter_name,
        bowler_name=ball.bowler_name,
        runs_batter=ball.runs_batter,
        extras=ball.extras,
        extra_type=ball.extra_type,
        total_runs=ball.total_runs,
        is_legal=ball.is_legal,
        wicket=ball.wicket,
        dismissal_type=ball.dismissal_type,
        fielder_name=ball.fielder_name,
        token=delivery_token(ball.runs_batter, ball.extras, ball.extra_type, ball.wicket),
        commentary=commentary,
        score=ScoreSnapshot(
            runs=ball.score_runs,
            wickets=ball.score_wickets,
            legal_balls=ball.score_legal_balls,
            overs=format_overs(ball.score_legal_balls),
            run_rate=compute_run_rate(ball.score_runs, ball.score_legal_balls),
        ),
        created_at=ball.created_at,
    )


async def get_balls_since(
    db: AsyncSession,
    match_id: str,
    since: int = 0,
    limit: int | None = None,
) -> list[BallEventResponse]:
    match_check = await db.execute(select(Match.id).where(Match.id == match_id))
    if match_check.scalar_one_or_none() is None:
        raise NotFoundError(f"Match '{match_id}' not found", code="MATCH_NOT_FOUND")

    stmt = (
        select(Ball, BallCommentary.content)
        .outerjoin(BallCommentary, BallCommentary.ball_id == Ball.id)
        .where(Ball.match_id == match_id, Ball.seq > since)
        .order_by(Ball.seq.asc())
    )
    if limit is not None:
        stmt = stmt.limit(limit)

    res = await db.execute(stmt)
    return [ball_to_response(ball, comm) for ball, comm in res.all()]


async def _settle_over_in_tx(
    db: AsyncSession,
    match_id: str,
    innings_id: uuid.UUID,
    innings_number: int,
    over_number: int,
) -> dict | None:
    """Idempotently settle predictions for a completed over inside current transaction."""
    stmt = select(OverSettlement).where(
        OverSettlement.match_id == match_id,
        OverSettlement.innings_number == innings_number,
        OverSettlement.over_number == over_number,
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    res = await db.execute(stmt)
    settlement = res.scalar_one_or_none()
    now = utc_now()

    if settlement is not None and settlement.status == "settled":
        return None

    runs_res = await db.execute(
        select(func.coalesce(func.sum(Ball.total_runs), 0)).where(
            Ball.match_id == match_id,
            Ball.innings_id == innings_id,
            Ball.over_number == over_number,
        )
    )
    actual_runs = int(runs_res.scalar_one() or 0)
    actual_bucket = bucket_for_runs(actual_runs)

    if settlement is None:
        settlement = OverSettlement(
            match_id=match_id,
            innings_number=innings_number,
            over_number=over_number,
            status="settled",
            actual_runs=actual_runs,
            actual_bucket=actual_bucket,
            locked_at=now,
            settled_at=now,
        )
        db.add(settlement)
    else:
        settlement.status = "settled"
        settlement.actual_runs = actual_runs
        settlement.actual_bucket = actual_bucket
        settlement.settled_at = now

    preds_res = await db.execute(
        select(Prediction).where(
            Prediction.match_id == match_id,
            Prediction.innings_number == innings_number,
            Prediction.over_number == over_number,
            Prediction.settled_at.is_(None),
        )
    )
    preds = preds_res.scalars().all()
    for pred in preds:
        pred.points = calculate_prediction_points(pred.bucket, actual_bucket)
        pred.settled_at = now

    event_payload = {
        "event_id": str(uuid.uuid4()),
        "type": "prediction_settled",
        "match_id": match_id,
        "innings": innings_number,
        "over_number": over_number,
        "actual_runs": actual_runs,
        "actual_bucket": actual_bucket,
        "settled_count": len(preds),
        "occurred_at": now.isoformat(),
    }
    db.add(
        OutboxEvent(
            match_id=match_id,
            event_seq=None,
            event_type="prediction_settled",
            payload=event_payload,
            created_at=now,
        )
    )
    return event_payload


async def _ensure_over_locked(
    db: AsyncSession, match_id: str, innings_number: int, over_number: int, now: datetime
) -> None:
    stmt = select(OverSettlement).where(
        OverSettlement.match_id == match_id,
        OverSettlement.innings_number == innings_number,
        OverSettlement.over_number == over_number,
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    res = await db.execute(stmt)
    row = res.scalar_one_or_none()
    if row is None:
        db.add(
            OverSettlement(
                match_id=match_id,
                innings_number=innings_number,
                over_number=over_number,
                status="locked",
                locked_at=now,
            )
        )
    elif row.status == "open":
        row.status = "locked"
        row.locked_at = now


async def _reset_for_new_demo_cycle(db: AsyncSession, match: Match, now: datetime) -> None:
    """Start a fresh demo match cycle while preserving monotonic match.last_seq."""
    # Delete previous innings/balls ONLY if needed? No! Preserve durable ball history.
    # Instead, update cycle_number and reset match/innings counters for demo replay:
    # Wait: if we keep old balls in innings_id, we update innings_number=1/2 in place only when
    # demo cycle restarts with clear boundary. To keep UNIQUE(match_id, innings_number) clean
    # while never deleting durable balls, we reset innings summary stats and increment cycle_number.
    res = await db.execute(select(Innings).where(Innings.match_id == match.id))
    for inn in res.scalars().all():
        if inn.innings_number == 1:
            inn.batting_team = match.team_a
            inn.bowling_team = match.team_b
            inn.total_runs = 0
            inn.wickets = 0
            inn.legal_balls = 0
            inn.extras_total = 0
            inn.status = "live"
            inn.started_at = now
            inn.completed_at = None
        else:
            inn.batting_team = match.team_b
            inn.bowling_team = match.team_a
            inn.total_runs = 0
            inn.wickets = 0
            inn.legal_balls = 0
            inn.extras_total = 0
            inn.status = "not_started"
            inn.started_at = None
            inn.completed_at = None

    batters, bowlers, _ = next_lineup_pair(match.team_a)
    match.cycle_number += 1
    match.current_innings = 1
    match.target = None
    match.status = "live"
    match.current_batter_a = batters[0]
    match.current_batter_b = batters[1]
    match.striker_index = 0
    match.current_bowler = bowlers[0]
    match.result_summary = None
    match.updated_at = now

    # Ensure over 1 settlement row is open for new cycle? Avoid clobbering settled rows in history
    # by leaving already-settled rows intact; new cycle starts cleanly with existing leaderboard.


async def commit_next_delivery(
    db: AsyncSession,
    match_id: str,
    spec: DeliverySpec | None = None,
    rng: random.Random | None = None,
) -> tuple[Ball, dict] | None:
    """Atomically commit a single delivery, update match/innings, lock/settle over, and enqueue outbox event."""
    is_pg = bool(db.bind and db.bind.dialect.name == "postgresql")
    match_stmt = select(Match).where(Match.id == match_id)
    if is_pg:
        match_stmt = match_stmt.with_for_update()
    match_res = await db.execute(match_stmt)
    match = match_res.scalar_one_or_none()
    if match is None or match.status == "paused":
        return None

    now = utc_now()
    if match.status == "completed":
        await _reset_for_new_demo_cycle(db, match, now)

    innings_stmt = select(Innings).where(
        Innings.match_id == match.id,
        Innings.innings_number == match.current_innings,
    )
    if is_pg:
        innings_stmt = innings_stmt.with_for_update()
    innings = (await db.execute(innings_stmt)).scalar_one_or_none()
    if innings is None:
        return None

    batters, bowlers, fielders = next_lineup_pair(innings.batting_team)
    delivery = spec if spec is not None else sample_delivery(rng=rng, fielders=fielders)

    over_num = current_over_number(innings.legal_balls)
    # Count physical deliveries already recorded in this over for current innings state
    deliv_count_res = await db.execute(
        select(func.count(Ball.id)).where(
            Ball.match_id == match.id,
            Ball.innings_id == innings.id,
            Ball.over_number == over_num,
            Ball.created_at >= (innings.started_at or match.created_at),
        )
    )
    delivery_num = int(deliv_count_res.scalar_one() or 0) + 1

    # Ensure active batters and bowler are initialized
    if not match.current_batter_a:
        match.current_batter_a = batters[0]
    if not match.current_batter_b:
        match.current_batter_b = batters[1]
    if not match.current_bowler:
        match.current_bowler = bowlers[(over_num - 1) % len(bowlers)]

    striker_name = (
        match.current_batter_a if match.striker_index == 0 else match.current_batter_b
    )
    bowler_name = match.current_bowler

    # Lock prediction window atomically when the over starts
    await _ensure_over_locked(db, match.id, innings.innings_number, over_num, now)

    # Allocate strictly increasing per-match sequence
    new_seq = match.last_seq + 1
    match.last_seq = new_seq

    # Update innings score
    innings.total_runs += delivery.total_runs
    innings.extras_total += delivery.extras
    if delivery.is_legal:
        innings.legal_balls += 1
    if delivery.wicket:
        innings.wickets = min(10, innings.wickets + 1)

    ball = Ball(
        match_id=match.id,
        innings_id=innings.id,
        innings_number=innings.innings_number,
        seq=new_seq,
        over_number=over_num,
        delivery_number=delivery_num,
        batter_name=striker_name,
        bowler_name=bowler_name,
        runs_batter=delivery.runs_batter,
        extras=delivery.extras,
        extra_type=delivery.extra_type,
        total_runs=delivery.total_runs,
        is_legal=delivery.is_legal,
        wicket=delivery.wicket,
        dismissal_type=delivery.dismissal_type,
        fielder_name=delivery.fielder_name,
        score_runs=innings.total_runs,
        score_wickets=innings.wickets,
        score_legal_balls=innings.legal_balls,
        created_at=now,
    )
    db.add(ball)
    await db.flush()

    # Rotate strike on odd runs
    if should_rotate_strike(delivery):
        match.striker_index = 1 - match.striker_index

    # Bring in next batter on wicket (if fewer than 10 wickets)
    if delivery.wicket and innings.wickets < 10:
        next_idx = min(innings.wickets + 1, len(batters) - 1)
        new_batter = batters[next_idx]
        if match.striker_index == 0:
            match.current_batter_a = new_batter
        else:
            match.current_batter_b = new_batter

    over_completed = delivery.is_legal and (innings.legal_balls % 6 == 0)
    if over_completed:
        match.striker_index = apply_over_completion_rotation(match.striker_index, True)
        match.current_bowler = bowlers[over_num % len(bowlers)]
        await _settle_over_in_tx(db, match.id, innings.id, innings.innings_number, over_num)

    # Check innings / match completion
    inn_done = is_innings_complete(
        innings_number=innings.innings_number,
        total_runs=innings.total_runs,
        wickets=innings.wickets,
        legal_balls=innings.legal_balls,
        overs_per_innings=match.overs_per_innings,
        target=match.target,
    )

    if inn_done:
        innings.status = "completed"
        innings.completed_at = now
        if over_num and not over_completed:
            await _settle_over_in_tx(db, match.id, innings.id, innings.innings_number, over_num)

        if innings.innings_number == 1:
            target = innings.total_runs + 1
            match.target = target
            match.current_innings = 2
            inn2_res = await db.execute(
                select(Innings).where(
                    Innings.match_id == match.id,
                    Innings.innings_number == 2,
                )
            )
            inn2 = inn2_res.scalar_one_or_none()
            if inn2 is None:
                inn2 = Innings(
                    match_id=match.id,
                    innings_number=2,
                    batting_team=match.team_b,
                    bowling_team=match.team_a,
                    total_runs=0,
                    wickets=0,
                    legal_balls=0,
                    extras_total=0,
                    status="live",
                    started_at=now,
                )
                db.add(inn2)
            else:
                inn2.batting_team = match.team_b
                inn2.bowling_team = match.team_a
                inn2.total_runs = 0
                inn2.wickets = 0
                inn2.legal_balls = 0
                inn2.extras_total = 0
                inn2.status = "live"
                inn2.started_at = now
                inn2.completed_at = None

            b2, bowl2, _ = next_lineup_pair(match.team_b)
            match.current_batter_a = b2[0]
            match.current_batter_b = b2[1]
            match.striker_index = 0
            match.current_bowler = bowl2[0]
        else:
            match.status = "completed"
            if match.target is not None and innings.total_runs >= match.target:
                wkts_left = 10 - innings.wickets
                match.result_summary = f"{innings.batting_team} won by {wkts_left} wickets"
            elif match.target is not None and innings.total_runs == match.target - 1:
                match.result_summary = "Match tied"
            else:
                runs_margin = (match.target - 1 - innings.total_runs) if match.target else 0
                match.result_summary = f"{innings.bowling_team} won by {runs_margin} runs"

    match.updated_at = now

    # Emit ball event via transactional outbox
    event_id = str(uuid.uuid4())
    fallback_text = build_fallback_commentary(
        batter_name=ball.batter_name,
        bowler_name=ball.bowler_name,
        runs_batter=ball.runs_batter,
        extras=ball.extras,
        extra_type=ball.extra_type,
        total_runs=ball.total_runs,
        wicket=ball.wicket,
        dismissal_type=ball.dismissal_type,
    )
    payload = {
        "event_id": event_id,
        "type": "ball",
        "match_id": match.id,
        "seq": ball.seq,
        "innings": ball.innings_number,
        "over_number": ball.over_number,
        "delivery_number": ball.delivery_number,
        "batter_name": ball.batter_name,
        "bowler_name": ball.bowler_name,
        "runs_batter": ball.runs_batter,
        "extras": ball.extras,
        "extra_type": ball.extra_type,
        "total_runs": ball.total_runs,
        "is_legal": ball.is_legal,
        "wicket": ball.wicket,
        "dismissal_type": ball.dismissal_type,
        "fielder_name": ball.fielder_name,
        "token": delivery_token(ball.runs_batter, ball.extras, ball.extra_type, ball.wicket),
        "commentary": fallback_text,
        "score": {
            "runs": ball.score_runs,
            "wickets": ball.score_wickets,
            "legal_balls": ball.score_legal_balls,
            "overs": format_overs(ball.score_legal_balls),
            "run_rate": compute_run_rate(ball.score_runs, ball.score_legal_balls),
        },
        "match_state": {
            "status": match.status,
            "current_innings": match.current_innings,
            "target": match.target,
            "current_batter_a": match.current_batter_a,
            "current_batter_b": match.current_batter_b,
            "striker_index": match.striker_index,
            "current_bowler": match.current_bowler,
            "result_summary": match.result_summary,
        },
        "created_at": now.isoformat(),
        "schema_version": 1,
    }
    db.add(
        OutboxEvent(
            id=uuid.UUID(event_id),
            match_id=match.id,
            event_seq=ball.seq,
            event_type="ball",
            payload=payload,
            created_at=now,
        )
    )

    await db.commit()
    await db.refresh(ball)
    return ball, payload


async def acquire_or_renew_lease(
    db: AsyncSession, match_id: str, owner_id: str, lease_seconds: int = 15
) -> tuple[bool, bool]:
    """Acquire or renew simulator lease. Returns (has_lease, is_paused)."""
    now = utc_now()
    expires = now + timedelta(seconds=lease_seconds)

    stmt = select(SimulatorLease).where(SimulatorLease.match_id == match_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    res = await db.execute(stmt)
    lease = res.scalar_one_or_none()

    if lease is None:
        lease = SimulatorLease(
            match_id=match_id,
            owner_id=owner_id,
            lease_expires_at=expires,
            heartbeat_at=now,
            is_paused=False,
        )
        db.add(lease)
        await db.commit()
        return True, False

    lease_exp = lease.lease_expires_at
    if lease_exp.tzinfo is None:
        lease_exp = lease_exp.replace(tzinfo=UTC)

    if lease.owner_id == owner_id or lease_exp < now:
        lease.owner_id = owner_id
        lease.lease_expires_at = expires
        lease.heartbeat_at = now
        await db.commit()
        return True, lease.is_paused

    await db.commit()
    return False, lease.is_paused


async def control_simulator(db: AsyncSession, match_id: str, action: str) -> SimulateResponse:
    res = await db.execute(select(Match).where(Match.id == match_id))
    match = res.scalar_one_or_none()
    if match is None:
        raise NotFoundError(f"Match '{match_id}' not found", code="MATCH_NOT_FOUND")

    lease_res = await db.execute(select(SimulatorLease).where(SimulatorLease.match_id == match_id))
    lease = lease_res.scalar_one_or_none()
    now = utc_now()

    if action == "pause":
        match.status = "paused"
        if lease is not None:
            lease.is_paused = True
        else:
            db.add(
                SimulatorLease(
                    match_id=match_id,
                    owner_id="admin-paused",
                    lease_expires_at=now,
                    heartbeat_at=now,
                    is_paused=True,
                )
            )
        await db.commit()
    elif action == "resume":
        if match.status == "paused":
            match.status = "live"
        if lease is not None:
            lease.is_paused = False
        await db.commit()

    is_paused = (lease.is_paused if lease else False) or match.status == "paused"
    if action == "pause":
        is_paused = True
    elif action == "resume":
        is_paused = False

    return SimulateResponse(
        match_id=match.id,
        simulator="paused" if is_paused else "running",
        last_seq=match.last_seq,
        match_status=match.status,
    )
