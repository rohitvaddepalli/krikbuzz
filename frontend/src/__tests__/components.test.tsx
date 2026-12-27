import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { ScoreboardCard } from "../components/match/ScoreboardCard";
import { CurrentOverStrip } from "../components/match/CurrentOverStrip";
import { Leaderboard } from "../components/predictions/Leaderboard";
import type { BallEvent, MatchSummary } from "../types/api";

const sampleMatch: MatchSummary = {
  id: "demo",
  title: "Krikbuzz Live Demo T20",
  team_a: "India XI",
  team_b: "Australia XI",
  batting_team: "Australia XI",
  bowling_team: "India XI",
  status: "live",
  current_innings: 2,
  overs_per_innings: 20,
  total_runs: 156,
  wickets: 4,
  legal_balls: 92,
  overs: "15.2",
  run_rate: 10.17,
  target: 191,
  required_runs: 35,
  balls_remaining: 28,
  required_run_rate: 7.5,
  current_batter_a: "T. Head",
  current_batter_b: "G. Maxwell",
  striker_index: 0,
  current_bowler: "J. Bumrah",
  result_summary: null,
  last_seq: 95,
  cycle_number: 1,
  simulated: true,
  updated_at: "2026-12-26T10:00:00Z",
};

const sampleBalls: BallEvent[] = [
  {
    type: "ball",
    match_id: "demo",
    seq: 94,
    innings: 2,
    over_number: 16,
    delivery_number: 1,
    batter_name: "T. Head",
    bowler_name: "J. Bumrah",
    runs_batter: 4,
    extras: 0,
    extra_type: null,
    total_runs: 4,
    is_legal: true,
    wicket: false,
    dismissal_type: null,
    fielder_name: null,
    token: "4",
    commentary: "FOUR! Driven through covers.",
    score: { runs: 156, wickets: 4, legal_balls: 91, overs: "15.1", run_rate: 10.29 },
    created_at: "2026-12-26T10:00:00Z",
  },
];

describe("Core UI Components", () => {
  it("renders scoreboard with target, required runs, and live badge", () => {
    render(
      <ScoreboardCard
        match={sampleMatch}
        connectionState="connected"
        lastUpdatedAt={new Date()}
      />
    );
    expect(screen.getByText("156/4")).toBeInTheDocument();
    expect(screen.getByText("(15.2 ov)")).toBeInTheDocument();
    expect(screen.getByText("Target")).toBeInTheDocument();
    expect(screen.getByText("191")).toBeInTheDocument();
    expect(screen.getByText("LIVE")).toBeInTheDocument();
  });

  it("hides LIVE badge and warns when reconnecting", () => {
    render(
      <ScoreboardCard
        match={sampleMatch}
        connectionState="reconnecting"
        lastUpdatedAt={new Date()}
      />
    );
    expect(screen.queryByText("LIVE")).not.toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(/Reconnecting/i);
  });

  it("renders current over tokens and total", () => {
    render(<CurrentOverStrip balls={sampleBalls} currentInnings={2} />);
    expect(screen.getByText("Over 16 Summary")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument();
    expect(screen.getByText("4 runs")).toBeInTheDocument();
  });

  it("renders leaderboard entries from props", () => {
    render(
      <Leaderboard
        entries={[
          { rank: 1, user_id: "u1", name: "Alice", points: 23, correct_predictions: 2 },
        ]}
      />
    );
    expect(screen.getByText("Alice")).toBeInTheDocument();
    expect(screen.getByText("23 pts")).toBeInTheDocument();
  });
});
