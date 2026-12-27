from __future__ import annotations

from app.core.deps import require_role
from app.db.session import get_db
from app.models.entities import User
from app.schemas.matches import (
    BallsHistoryResponse,
    MatchesListResponse,
    MatchSummary,
    SimulateRequest,
    SimulateResponse,
)
from app.services.matches.service import (
    control_simulator,
    get_balls_since,
    get_match_summary,
    list_matches,
)
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.get("", response_model=MatchesListResponse)
async def get_matches(db: AsyncSession = Depends(get_db)) -> MatchesListResponse:
    return MatchesListResponse(matches=await list_matches(db))


@router.get("/{match_id}", response_model=MatchSummary)
async def get_match(match_id: str, db: AsyncSession = Depends(get_db)) -> MatchSummary:
    return await get_match_summary(db, match_id)


@router.get("/{match_id}/balls", response_model=BallsHistoryResponse)
async def get_match_balls(
    match_id: str,
    since: int = Query(default=0, ge=0, description="Return deliveries with seq > since"),
    limit: int | None = Query(default=None, ge=1, le=2000),
    db: AsyncSession = Depends(get_db),
) -> BallsHistoryResponse:
    balls = await get_balls_since(db, match_id=match_id, since=since, limit=limit)
    return BallsHistoryResponse(balls=balls)


@router.post("/{match_id}/simulate", response_model=SimulateResponse)
async def simulate_control(
    match_id: str,
    payload: SimulateRequest,
    _admin: User = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
) -> SimulateResponse:
    return await control_simulator(db, match_id=match_id, action=payload.action)
