import { Pause, Play, Radio } from "lucide-react";
import type { MatchSummary } from "../../types/api";
import { formatRunRate } from "../../lib/format-cricket";
import { ConnectionStatus } from "../feedback/ConnectionStatus";
import type { ConnectionState } from "../../hooks/useMatchSocket";

interface ScoreboardCardProps {
  match: MatchSummary;
  connectionState: ConnectionState;
  lastUpdatedAt: Date | null;
  isAdmin?: boolean;
  onSimulateControl?: (action: "pause" | "resume") => void;
  simLoading?: boolean;
}

export function ScoreboardCard({
  match,
  connectionState,
  lastUpdatedAt,
  isAdmin = false,
  onSimulateControl,
  simLoading = false,
}: ScoreboardCardProps) {
  const isActuallyLive = match.status === "live" && connectionState === "connected";
  const striker =
    match.striker_index === 0 ? match.current_batter_a : match.current_batter_b;
  const nonStriker =
    match.striker_index === 0 ? match.current_batter_b : match.current_batter_a;

  return (
    <section
      aria-label="Live Scoreboard"
      className="rounded-2xl border border-border bg-surface p-5 sm:p-6"
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium uppercase tracking-wider text-text-secondary">
            {match.title} • Innings {match.current_innings}
          </span>
          {match.simulated && (
            <span className="rounded border border-info/40 bg-info/10 px-2 py-0.5 text-[11px] font-medium text-info">
              Simulated Demo
            </span>
          )}
          {isActuallyLive ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-danger/20 px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-danger">
              <Radio className="h-3 w-3" aria-hidden="true" />
              LIVE
            </span>
          ) : (
            <span className="rounded-full border border-border bg-surface-raised px-2.5 py-0.5 text-[11px] font-semibold uppercase text-text-secondary">
              {match.status}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <ConnectionStatus state={connectionState} lastUpdatedAt={lastUpdatedAt} />
          {isAdmin && onSimulateControl && (
            <button
              type="button"
              disabled={simLoading}
              onClick={() =>
                onSimulateControl(match.status === "paused" ? "resume" : "pause")
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface-raised px-2.5 py-1 text-xs font-medium text-text-primary transition-colors hover:border-accent/60 disabled:opacity-50"
            >
              {match.status === "paused" ? (
                <>
                  <Play className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                  Resume Sim
                </>
              ) : (
                <>
                  <Pause className="h-3.5 w-3.5 text-warning" aria-hidden="true" />
                  Pause Sim
                </>
              )}
            </button>
          )}
        </div>
      </div>

      <div className="grid gap-5 md:grid-cols-12 md:items-center">
        <div className="md:col-span-7">
          <div className="text-sm font-medium text-text-secondary">
            {match.batting_team} <span className="text-border">vs</span> {match.bowling_team}
          </div>
          <div className="mt-1 flex items-baseline gap-3" aria-live="polite" aria-atomic="true">
            <span className="tabular-nums text-4xl font-extrabold tracking-tight text-text-primary sm:text-5xl">
              {match.total_runs}/{match.wickets}
            </span>
            <span className="tabular-nums text-lg font-medium text-text-secondary">
              ({match.overs} ov)
            </span>
          </div>
          {match.result_summary && (
            <p className="mt-2 text-sm font-semibold text-accent">{match.result_summary}</p>
          )}
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:col-span-5">
          <div className="rounded-xl border border-border bg-surface-raised p-3">
            <div className="text-[11px] uppercase tracking-wide text-text-secondary">CRR</div>
            <div className="tabular-nums mt-0.5 text-lg font-bold text-text-primary">
              {formatRunRate(match.run_rate)}
            </div>
          </div>

          {match.current_innings === 2 && match.target !== null ? (
            <>
              <div className="rounded-xl border border-border bg-surface-raised p-3">
                <div className="text-[11px] uppercase tracking-wide text-text-secondary">
                  Target
                </div>
                <div className="tabular-nums mt-0.5 text-lg font-bold text-accent">
                  {match.target}
                </div>
              </div>
              <div className="col-span-2 rounded-xl border border-border bg-surface-raised p-3 sm:col-span-1">
                <div className="text-[11px] uppercase tracking-wide text-text-secondary">
                  RRR
                </div>
                <div className="tabular-nums mt-0.5 text-lg font-bold text-warning">
                  {formatRunRate(match.required_run_rate)}
                </div>
              </div>
            </>
          ) : (
            <div className="rounded-xl border border-border bg-surface-raised p-3">
              <div className="text-[11px] uppercase tracking-wide text-text-secondary">
                Balls Left
              </div>
              <div className="tabular-nums mt-0.5 text-lg font-bold text-text-primary">
                {match.balls_remaining ?? match.overs_per_innings * 6 - match.legal_balls}
              </div>
            </div>
          )}
        </div>
      </div>

      {match.current_innings === 2 && match.required_runs !== null && (
        <div className="mt-4 rounded-xl border border-accent/30 bg-accent/5 px-4 py-2.5 text-sm text-text-primary">
          <span className="font-semibold text-accent">{match.batting_team}</span> need{" "}
          <span className="tabular-nums font-bold">{match.required_runs}</span> runs from{" "}
          <span className="tabular-nums font-bold">{match.balls_remaining ?? 0}</span> balls
        </div>
      )}

      <div className="mt-4 grid gap-3 border-t border-border pt-4 text-sm sm:grid-cols-2">
        <div>
          <div className="text-[11px] uppercase tracking-wide text-text-secondary">
            At the Crease
          </div>
          <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-text-primary">
            <span>
              <strong className="font-semibold">{striker ?? "—"}</strong>{" "}
              <span className="text-accent">*</span>
            </span>
            <span className="text-text-secondary">{nonStriker ?? "—"}</span>
          </div>
        </div>
        <div>
          <div className="text-[11px] uppercase tracking-wide text-text-secondary">
            Current Bowler
          </div>
          <div className="mt-1 font-medium text-text-primary">{match.current_bowler ?? "—"}</div>
        </div>
      </div>
    </section>
  );
}
