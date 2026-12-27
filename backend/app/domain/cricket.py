from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Literal

ExtraType = Literal["wide", "no_ball", "bye", "leg_bye", "penalty"]
DismissalType = Literal["bowled", "caught", "lbw", "run_out", "stumped"]

TEAM_A_NAME = "India XI"
TEAM_B_NAME = "Australia XI"

TEAM_A_BATTERS = [
    "R. Sharma",
    "V. Kohli",
    "S. Yadav",
    "K. Rahul",
    "H. Pandya",
    "R. Jadeja",
    "R. Pant",
    "A. Patel",
    "K. Yadav",
    "J. Bumrah",
    "M. Siraj",
]

TEAM_A_BOWLERS = [
    "J. Bumrah",
    "M. Siraj",
    "H. Pandya",
    "R. Jadeja",
    "K. Yadav",
    "A. Patel",
]

TEAM_B_BATTERS = [
    "T. Head",
    "M. Marsh",
    "S. Smith",
    "G. Maxwell",
    "J. Inglis",
    "M. Stoinis",
    "T. David",
    "P. Cummins",
    "M. Starc",
    "A. Zampa",
    "J. Hazlewood",
]

TEAM_B_BOWLERS = [
    "M. Starc",
    "P. Cummins",
    "J. Hazlewood",
    "A. Zampa",
    "G. Maxwell",
    "M. Stoinis",
]

FIELDERS_A = ["V. Kohli", "R. Jadeja", "S. Yadav", "H. Pandya", "R. Pant"]
FIELDERS_B = ["G. Maxwell", "S. Smith", "M. Marsh", "J. Inglis", "P. Cummins"]


@dataclass(frozen=True)
class DeliverySpec:
    """Validated physical delivery outcome."""

    runs_batter: int
    extras: int = 0
    extra_type: ExtraType | None = None
    wicket: bool = False
    dismissal_type: DismissalType | None = None
    fielder_name: str | None = None

    def __post_init__(self) -> None:
        if self.runs_batter < 0 or self.extras < 0:
            raise ValueError("Runs and extras must be non-negative")
        if self.wicket and self.dismissal_type is None:
            raise ValueError("Wicket deliveries must specify a dismissal_type")
        if not self.wicket and self.dismissal_type is not None:
            raise ValueError("Non-wicket deliveries cannot have a dismissal_type")

    @property
    def total_runs(self) -> int:
        return self.runs_batter + self.extras

    @property
    def is_legal(self) -> bool:
        return self.extra_type not in ("wide", "no_ball")


@dataclass(frozen=True)
class ReconstructedScore:
    total_runs: int
    wickets: int
    legal_balls: int
    extras_total: int
    overs: str
    run_rate: float


def format_overs(legal_balls: int) -> str:
    if legal_balls < 0:
        raise ValueError("legal_balls must be non-negative")
    completed = legal_balls // 6
    balls_in_over = legal_balls % 6
    return f"{completed}.{balls_in_over}"


def compute_run_rate(total_runs: int, legal_balls: int) -> float:
    if legal_balls <= 0:
        return 0.0
    return round(total_runs / (legal_balls / 6.0), 2)


def compute_required_runs(target: int | None, total_runs: int) -> int | None:
    if target is None:
        return None
    return max(0, target - total_runs)


def compute_balls_remaining(overs_per_innings: int, legal_balls: int) -> int:
    total_legal = overs_per_innings * 6
    return max(0, total_legal - legal_balls)


def compute_required_run_rate(
    target: int | None, total_runs: int, overs_per_innings: int, legal_balls: int
) -> float | None:
    if target is None:
        return None
    needed = max(0, target - total_runs)
    if needed == 0:
        return 0.0
    balls_left = compute_balls_remaining(overs_per_innings, legal_balls)
    if balls_left <= 0:
        return 0.0
    return round(needed / (balls_left / 6.0), 2)


def current_over_number(legal_balls_before: int) -> int:
    """1-based over number for the next delivery to be bowled."""
    return (legal_balls_before // 6) + 1


def should_rotate_strike(delivery: DeliverySpec) -> bool:
    """Odd runs completed by running rotate strike."""
    if delivery.extra_type == "wide":
        # Wide penalty is 1 extra; additional running extras rotate strike
        running_runs = max(0, delivery.extras - 1)
        return running_runs % 2 == 1
    if delivery.extra_type == "no_ball":
        # No-ball penalty is 1 extra; batter runs rotate strike
        return delivery.runs_batter % 2 == 1
    if delivery.extra_type in ("bye", "leg_bye"):
        return delivery.extras % 2 == 1
    return delivery.runs_batter % 2 == 1


def apply_over_completion_rotation(striker_index: int, completed_over: bool) -> int:
    """Swap strike at the end of a legal 6-ball over."""
    if completed_over:
        return 1 - striker_index
    return striker_index


def is_innings_complete(
    *,
    innings_number: int,
    total_runs: int,
    wickets: int,
    legal_balls: int,
    overs_per_innings: int,
    target: int | None,
) -> bool:
    if wickets >= 10:
        return True
    if legal_balls >= overs_per_innings * 6:
        return True
    if innings_number == 2 and target is not None and total_runs >= target:
        return True
    return False


def reconstruct_score(deliveries: list[DeliverySpec]) -> ReconstructedScore:
    total_runs = 0
    wickets = 0
    legal_balls = 0
    extras_total = 0

    for d in deliveries:
        total_runs += d.total_runs
        extras_total += d.extras
        if d.is_legal:
            legal_balls += 1
        if d.wicket:
            wickets = min(10, wickets + 1)

    return ReconstructedScore(
        total_runs=total_runs,
        wickets=wickets,
        legal_balls=legal_balls,
        extras_total=extras_total,
        overs=format_overs(legal_balls),
        run_rate=compute_run_rate(total_runs, legal_balls),
    )


def delivery_token(
    runs_batter: int,
    extras: int,
    extra_type: str | None,
    wicket: bool,
) -> str:
    if wicket:
        return "W"
    if extra_type == "wide":
        return f"{extras}Wd" if extras > 1 else "Wd"
    if extra_type == "no_ball":
        total = runs_batter + extras
        return f"{total}Nb" if runs_batter > 0 else "Nb"
    if extra_type == "leg_bye":
        return f"{extras}Lb"
    if extra_type == "bye":
        return f"{extras}B"
    return str(runs_batter)


def build_fallback_commentary(
    *,
    batter_name: str,
    bowler_name: str,
    runs_batter: int,
    extras: int,
    extra_type: str | None,
    total_runs: int,
    wicket: bool,
    dismissal_type: str | None = None,
) -> str:
    """Deterministic grounded commentary strictly derived from delivery facts."""
    if wicket:
        d_label = (dismissal_type or "out").replace("_", " ")
        return f"WICKET! {batter_name} is dismissed ({d_label}) off {bowler_name}."
    if extra_type == "wide":
        if extras == 1:
            return f"Wide ball from {bowler_name}; 1 extra added."
        return f"Wide ball from {bowler_name}; {extras} extras added."
    if extra_type == "no_ball":
        if runs_batter > 0:
            return f"No-ball from {bowler_name}; {total_runs} runs added ({runs_batter} off the bat)."
        return f"No-ball from {bowler_name}; 1 extra added."
    if extra_type == "leg_bye":
        unit = "run" if extras == 1 else "runs"
        return f"Leg bye! {extras} {unit} added off {bowler_name}'s delivery."
    if extra_type == "bye":
        unit = "run" if extras == 1 else "runs"
        return f"Bye! {extras} {unit} taken off {bowler_name}'s delivery."
    if runs_batter == 6:
        return f"SIX! {batter_name} clears the rope off {bowler_name} for six runs."
    if runs_batter == 4:
        return f"FOUR! {batter_name} scores four runs off {bowler_name}."
    if total_runs == 0:
        return f"Dot ball. No run from {batter_name} against {bowler_name}."
    unit = "run" if total_runs == 1 else "runs"
    return f"{batter_name} takes {total_runs} {unit} off {bowler_name}."


def sample_delivery(rng: random.Random | None = None, fielders: list[str] | None = None) -> DeliverySpec:
    """Sample a realistic T20 delivery outcome."""
    r = rng or random.Random()
    fielder_pool = fielders or FIELDERS_B
    roll = r.random()

    if roll < 0.30:
        return DeliverySpec(runs_batter=0)
    if roll < 0.59:
        return DeliverySpec(runs_batter=1)
    if roll < 0.69:
        return DeliverySpec(runs_batter=2)
    if roll < 0.71:
        return DeliverySpec(runs_batter=3)
    if roll < 0.83:
        return DeliverySpec(runs_batter=4)
    if roll < 0.885:
        return DeliverySpec(runs_batter=6)
    if roll < 0.935:
        dismissal: DismissalType = r.choice(["caught", "bowled", "lbw", "run_out", "stumped"])
        fielder = r.choice(fielder_pool) if dismissal in ("caught", "run_out", "stumped") else None
        return DeliverySpec(
            runs_batter=0,
            wicket=True,
            dismissal_type=dismissal,
            fielder_name=fielder,
        )
    if roll < 0.965:
        return DeliverySpec(runs_batter=0, extras=1, extra_type="wide")
    if roll < 0.980:
        nb_bat = r.choice([0, 0, 1, 4])
        return DeliverySpec(runs_batter=nb_bat, extras=1, extra_type="no_ball")
    if roll < 0.990:
        return DeliverySpec(runs_batter=0, extras=1, extra_type="leg_bye")
    return DeliverySpec(runs_batter=0, extras=1, extra_type="bye")


def next_lineup_pair(team_name: str) -> tuple[list[str], list[str], list[str]]:
    if team_name == TEAM_A_NAME:
        return TEAM_A_BATTERS, TEAM_B_BOWLERS, FIELDERS_B
    return TEAM_B_BATTERS, TEAM_A_BOWLERS, FIELDERS_A
