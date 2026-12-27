from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ScoreSnapshot(BaseModel):
    runs: int
    wickets: int
    legal_balls: int
    overs: str
    run_rate: float


class MatchSummary(BaseModel):
    id: str
    title: str
    team_a: str
    team_b: str
    batting_team: str
    bowling_team: str
    status: str
    current_innings: int
    overs_per_innings: int
    total_runs: int
    wickets: int
    legal_balls: int
    overs: str
    run_rate: float
    target: int | None = None
    required_runs: int | None = None
    balls_remaining: int | None = None
    required_run_rate: float | None = None
    current_batter_a: str | None = None
    current_batter_b: str | None = None
    striker_index: int = 0
    current_bowler: str | None = None
    result_summary: str | None = None
    last_seq: int
    cycle_number: int = 1
    simulated: bool = True
    updated_at: datetime


class MatchesListResponse(BaseModel):
    matches: list[MatchSummary]


class BallEventResponse(BaseModel):
    type: str = "ball"
    match_id: str
    seq: int
    innings: int
    over_number: int
    delivery_number: int
    batter_name: str
    bowler_name: str
    runs_batter: int
    extras: int
    extra_type: str | None = None
    total_runs: int
    is_legal: bool
    wicket: bool
    dismissal_type: str | None = None
    fielder_name: str | None = None
    token: str
    commentary: str | None = None
    score: ScoreSnapshot
    created_at: datetime


class BallsHistoryResponse(BaseModel):
    balls: list[BallEventResponse]


class SimulateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action: Literal["status", "pause", "resume"] = "status"


class SimulateResponse(BaseModel):
    match_id: str
    simulator: Literal["running", "paused"]
    last_seq: int
    match_status: str
