from __future__ import annotations

import pytest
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
    reconstruct_score,
    should_rotate_strike,
)
from app.domain.predictions import bucket_for_runs, calculate_prediction_points


@pytest.mark.parametrize(
    ("spec", "expected_total", "expected_legal", "expected_token"),
    [
        (DeliverySpec(runs_batter=0), 0, True, "0"),
        (DeliverySpec(runs_batter=1), 1, True, "1"),
        (DeliverySpec(runs_batter=4), 4, True, "4"),
        (DeliverySpec(runs_batter=6), 6, True, "6"),
        (DeliverySpec(runs_batter=0, extras=1, extra_type="wide"), 1, False, "Wd"),
        (DeliverySpec(runs_batter=0, extras=2, extra_type="wide"), 2, False, "2Wd"),
        (DeliverySpec(runs_batter=0, extras=1, extra_type="no_ball"), 1, False, "Nb"),
        (DeliverySpec(runs_batter=4, extras=1, extra_type="no_ball"), 5, False, "5Nb"),
        (DeliverySpec(runs_batter=0, extras=1, extra_type="bye"), 1, True, "1B"),
        (DeliverySpec(runs_batter=0, extras=2, extra_type="leg_bye"), 2, True, "2Lb"),
        (
            DeliverySpec(runs_batter=0, wicket=True, dismissal_type="bowled"),
            0,
            True,
            "W",
        ),
        (
            DeliverySpec(
                runs_batter=0,
                extras=1,
                extra_type="wide",
                wicket=True,
                dismissal_type="run_out",
            ),
            1,
            False,
            "W",
        ),
    ],
)
def test_delivery_semantics(
    spec: DeliverySpec, expected_total: int, expected_legal: bool, expected_token: str
) -> None:
    assert spec.total_runs == expected_total
    assert spec.is_legal is expected_legal
    assert delivery_token(spec.runs_batter, spec.extras, spec.extra_type, spec.wicket) == expected_token


def test_over_notation_and_run_rates() -> None:
    assert format_overs(0) == "0.0"
    assert format_overs(5) == "0.5"
    assert format_overs(6) == "1.0"
    assert format_overs(110) == "18.2"

    assert compute_run_rate(10, 0) == 0.0
    assert compute_run_rate(12, 6) == 12.0
    assert compute_run_rate(156, 110) == 8.51

    assert compute_required_runs(191, 156) == 35
    assert compute_required_runs(191, 195) == 0
    assert compute_required_runs(None, 50) is None

    assert compute_balls_remaining(20, 92) == 28
    assert compute_required_run_rate(191, 156, 20, 92) == 7.5
    assert compute_required_run_rate(None, 50, 20, 30) is None


def test_over_number_and_strike_rotation() -> None:
    assert current_over_number(0) == 1
    assert current_over_number(5) == 1
    assert current_over_number(6) == 2

    assert should_rotate_strike(DeliverySpec(runs_batter=1)) is True
    assert should_rotate_strike(DeliverySpec(runs_batter=2)) is False
    assert should_rotate_strike(DeliverySpec(runs_batter=0, extras=1, extra_type="wide")) is False
    assert should_rotate_strike(DeliverySpec(runs_batter=0, extras=1, extra_type="leg_bye")) is True
    assert should_rotate_strike(DeliverySpec(runs_batter=1, extras=1, extra_type="no_ball")) is True
    assert apply_over_completion_rotation(0, True) == 1
    assert apply_over_completion_rotation(1, False) == 1


def test_score_reconstruction_with_extras_and_wickets() -> None:
    deliveries = [
        DeliverySpec(runs_batter=4),
        DeliverySpec(runs_batter=0, extras=1, extra_type="wide"),
        DeliverySpec(runs_batter=1, extras=1, extra_type="no_ball"),
        DeliverySpec(runs_batter=0, wicket=True, dismissal_type="caught", fielder_name="F1"),
        DeliverySpec(runs_batter=0, extras=2, extra_type="leg_bye"),
        DeliverySpec(runs_batter=6),
        DeliverySpec(runs_batter=1),
        DeliverySpec(runs_batter=0),
    ]
    score = reconstruct_score(deliveries)
    assert score.total_runs == 16
    assert score.extras_total == 4
    assert score.wickets == 1
    assert score.legal_balls == 6
    assert score.overs == "1.0"
    assert score.run_rate == 16.0


def test_innings_completion() -> None:
    assert is_innings_complete(
        innings_number=1, total_runs=100, wickets=10, legal_balls=60, overs_per_innings=20, target=None
    )
    assert is_innings_complete(
        innings_number=1, total_runs=150, wickets=4, legal_balls=120, overs_per_innings=20, target=None
    )
    assert is_innings_complete(
        innings_number=2, total_runs=160, wickets=3, legal_balls=95, overs_per_innings=20, target=160
    )
    assert not is_innings_complete(
        innings_number=2, total_runs=159, wickets=3, legal_balls=95, overs_per_innings=20, target=160
    )


def test_fallback_commentary_grounded() -> None:
    line = build_fallback_commentary(
        batter_name="V. Kohli",
        bowler_name="M. Starc",
        runs_batter=4,
        extras=0,
        extra_type=None,
        total_runs=4,
        wicket=False,
    )
    assert "FOUR" in line
    assert "V. Kohli" in line
    assert "M. Starc" in line


@pytest.mark.parametrize(
    ("runs", "expected_bucket"),
    [(0, "0-5"), (5, "0-5"), (6, "6-10"), (10, "6-10"), (11, "11+"), (24, "11+")],
)
def test_prediction_buckets(runs: int, expected_bucket: str) -> None:
    assert bucket_for_runs(runs) == expected_bucket


@pytest.mark.parametrize(
    ("predicted", "actual", "expected_points"),
    [
        ("0-5", "0-5", 10),
        ("6-10", "6-10", 10),
        ("11+", "11+", 10),
        ("0-5", "6-10", 3),
        ("6-10", "0-5", 3),
        ("6-10", "11+", 3),
        ("11+", "6-10", 3),
        ("0-5", "11+", 0),
        ("11+", "0-5", 0),
    ],
)
def test_prediction_points(predicted: str, actual: str, expected_points: int) -> None:
    assert calculate_prediction_points(predicted, actual) == expected_points
