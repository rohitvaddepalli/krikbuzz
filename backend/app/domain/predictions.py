from __future__ import annotations

from typing import Literal

PredictionBucket = Literal["0-5", "6-10", "11+"]

BUCKET_ORDER: tuple[PredictionBucket, ...] = ("0-5", "6-10", "11+")
ALLOWED_BUCKETS: frozenset[str] = frozenset(BUCKET_ORDER)


def bucket_for_runs(runs: int) -> PredictionBucket:
    if runs < 0:
        raise ValueError("Runs in an over cannot be negative")
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def calculate_prediction_points(predicted_bucket: str, actual_bucket: str) -> int:
    if predicted_bucket not in ALLOWED_BUCKETS or actual_bucket not in ALLOWED_BUCKETS:
        raise ValueError("Invalid prediction bucket")
    if predicted_bucket == actual_bucket:
        return 10
    p_idx = BUCKET_ORDER.index(predicted_bucket)  # type: ignore[arg-type]
    a_idx = BUCKET_ORDER.index(actual_bucket)  # type: ignore[arg-type]
    if abs(p_idx - a_idx) == 1:
        return 3
    return 0
