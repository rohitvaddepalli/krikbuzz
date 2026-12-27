from __future__ import annotations

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.entities import User
from app.schemas.predictions import (
    LeaderboardResponse,
    MyPredictionsResponse,
    PredictionRequest,
    PredictionResponse,
)
from app.services.predictions.service import (
    get_leaderboard,
    get_my_predictions,
    submit_prediction,
)
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/api/matches", tags=["predictions"])


@router.post(
    "/{match_id}/predictions",
    response_model=PredictionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_prediction(
    match_id: str,
    payload: PredictionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PredictionResponse:
    return await submit_prediction(db, match_id=match_id, user=current_user, payload=payload)


@router.get("/{match_id}/predictions/me", response_model=MyPredictionsResponse)
async def list_my_predictions(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MyPredictionsResponse:
    return await get_my_predictions(db, match_id=match_id, user=current_user)


@router.get("/{match_id}/leaderboard", response_model=LeaderboardResponse)
async def read_leaderboard(
    match_id: str,
    db: AsyncSession = Depends(get_db),
) -> LeaderboardResponse:
    return await get_leaderboard(db, match_id=match_id)
