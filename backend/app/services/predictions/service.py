from __future__ import annotations

from app.core.errors import ConflictError, NotFoundError, ValidationDomainError
from app.domain.cricket import current_over_number
from app.models.entities import Innings, Match, OverSettlement, Prediction, User
from app.schemas.predictions import (
    LeaderboardEntry,
    LeaderboardResponse,
    MyPredictionsResponse,
    PredictionRequest,
    PredictionResponse,
)
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession


def _to_prediction_response(p: Prediction) -> PredictionResponse:
    is_settled = p.settled_at is not None
    return PredictionResponse(
        id=str(p.id),
        match_id=p.match_id,
        innings=p.innings_number,
        over=p.over_number,
        bucket=p.bucket,
        points=p.points if is_settled else None,
        status="settled" if is_settled else "submitted",
        created_at=p.created_at,
    )


async def submit_prediction(
    db: AsyncSession,
    match_id: str,
    user: User,
    payload: PredictionRequest,
) -> PredictionResponse:
    is_pg = bool(db.bind and db.bind.dialect.name == "postgresql")

    match_stmt = select(Match).where(Match.id == match_id)
    if is_pg:
        match_stmt = match_stmt.with_for_update()
    match = (await db.execute(match_stmt)).scalar_one_or_none()
    if match is None:
        raise NotFoundError(f"Match '{match_id}' not found", code="MATCH_NOT_FOUND")

    if payload.over > match.overs_per_innings:
        raise ValidationDomainError(
            f"Over {payload.over} exceeds match length ({match.overs_per_innings} overs)",
            code="INVALID_OVER",
        )

    if payload.innings < match.current_innings:
        raise ConflictError(
            f"Innings {payload.innings} has already completed; prediction locked",
            code="PREDICTION_LOCKED",
        )

    # Check active innings progress under lock
    if payload.innings == match.current_innings:
        inn_stmt = select(Innings).where(
            Innings.match_id == match_id,
            Innings.innings_number == payload.innings,
        )
        if is_pg:
            inn_stmt = inn_stmt.with_for_update()
        innings = (await db.execute(inn_stmt)).scalar_one_or_none()
        if innings is not None:
            current_over = current_over_number(innings.legal_balls)
            if innings.legal_balls > 0 and payload.over <= current_over:
                raise ConflictError(
                    f"Over {payload.over} has already started; predictions are locked",
                    code="PREDICTION_LOCKED",
                )

    # Check OverSettlement row state atomically
    os_stmt = select(OverSettlement).where(
        OverSettlement.match_id == match_id,
        OverSettlement.innings_number == payload.innings,
        OverSettlement.over_number == payload.over,
    )
    if is_pg:
        os_stmt = os_stmt.with_for_update()
    settlement = (await db.execute(os_stmt)).scalar_one_or_none()
    if settlement is not None and settlement.status in ("locked", "settled"):
        raise ConflictError(
            f"Over {payload.over} is already {settlement.status}; predictions are locked",
            code="PREDICTION_LOCKED",
        )

    # Check duplicate prediction
    dup_res = await db.execute(
        select(Prediction.id).where(
            Prediction.user_id == user.id,
            Prediction.match_id == match_id,
            Prediction.innings_number == payload.innings,
            Prediction.over_number == payload.over,
        )
    )
    if dup_res.scalar_one_or_none() is not None:
        raise ConflictError(
            f"You have already predicted innings {payload.innings}, over {payload.over}",
            code="PREDICTION_DUPLICATE",
        )

    prediction = Prediction(
        user_id=user.id,
        match_id=match_id,
        innings_number=payload.innings,
        over_number=payload.over,
        bucket=payload.bucket,
        points=0,
        settled_at=None,
    )
    db.add(prediction)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(
            f"You have already predicted innings {payload.innings}, over {payload.over}",
            code="PREDICTION_DUPLICATE",
        ) from exc
    await db.refresh(prediction)
    return _to_prediction_response(prediction)


async def get_my_predictions(
    db: AsyncSession, match_id: str, user: User
) -> MyPredictionsResponse:
    match = (await db.execute(select(Match).where(Match.id == match_id))).scalar_one_or_none()
    if match is None:
        raise NotFoundError(f"Match '{match_id}' not found", code="MATCH_NOT_FOUND")

    inn = (
        await db.execute(
            select(Innings).where(
                Innings.match_id == match_id,
                Innings.innings_number == match.current_innings,
            )
        )
    ).scalar_one_or_none()
    legal_balls = inn.legal_balls if inn else 0
    # If no balls bowled yet in over 1, over 1 is open; otherwise next over is open
    if legal_balls == 0:
        target_over = 1
    else:
        target_over = current_over_number(legal_balls) + 1
    if target_over > match.overs_per_innings:
        target_over = match.overs_per_innings

    preds_res = await db.execute(
        select(Prediction)
        .where(Prediction.match_id == match_id, Prediction.user_id == user.id)
        .order_by(Prediction.innings_number.desc(), Prediction.over_number.desc())
    )
    preds = [_to_prediction_response(p) for p in preds_res.scalars().all()]

    return MyPredictionsResponse(
        match_id=match_id,
        target_innings=match.current_innings,
        target_over=target_over,
        predictions=preds,
    )


async def get_leaderboard(db: AsyncSession, match_id: str) -> LeaderboardResponse:
    match_exists = (
        await db.execute(select(Match.id).where(Match.id == match_id))
    ).scalar_one_or_none()
    if match_exists is None:
        raise NotFoundError(f"Match '{match_id}' not found", code="MATCH_NOT_FOUND")

    correct_expr = func.sum(case((Prediction.points == 10, 1), else_=0))
    total_points_expr = func.coalesce(func.sum(Prediction.points), 0)

    stmt = (
        select(
            User.id,
            User.name,
            total_points_expr.label("points"),
            correct_expr.label("correct_predictions"),
        )
        .join(Prediction, Prediction.user_id == User.id)
        .where(Prediction.match_id == match_id, Prediction.settled_at.is_not(None))
        .group_by(User.id, User.name)
        .order_by(
            total_points_expr.desc(),
            correct_expr.desc(),
            User.id.asc(),
        )
        .limit(100)
    )
    rows = (await db.execute(stmt)).all()
    entries = [
        LeaderboardEntry(
            rank=idx + 1,
            user_id=str(row.id),
            name=row.name,
            points=int(row.points or 0),
            correct_predictions=int(row.correct_predictions or 0),
        )
        for idx, row in enumerate(rows)
    ]
    return LeaderboardResponse(match_id=match_id, leaderboard=entries)
