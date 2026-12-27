from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    innings: int = Field(ge=1, le=2)
    over: int = Field(ge=1, le=50)
    bucket: Literal["0-5", "6-10", "11+"]


class PredictionResponse(BaseModel):
    id: str
    match_id: str
    innings: int
    over: int
    bucket: str
    points: int | None = None
    status: Literal["submitted", "settled"]
    created_at: datetime


class MyPredictionsResponse(BaseModel):
    match_id: str
    target_innings: int
    target_over: int
    predictions: list[PredictionResponse]


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: str
    name: str
    points: int
    correct_predictions: int


class LeaderboardResponse(BaseModel):
    match_id: str
    leaderboard: list[LeaderboardEntry]
