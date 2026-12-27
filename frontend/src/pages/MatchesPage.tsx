import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ArrowRight, Radio, RefreshCw } from "lucide-react";
import { api } from "../lib/api-client";
import { formatRunRate } from "../lib/format-cricket";

export function MatchesPage() {
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["matches"],
    queryFn: api.getMatches,
    refetchInterval: 5000,
  });

  const matches = data?.matches ?? [];

  return (
    <main className="mx-auto max-w-5xl px-4 py-8">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-text-primary sm:text-3xl">
            Live Matches
          </h1>
          <p className="mt-1 text-sm text-text-secondary">
            Real-time cricket scores, ball-by-ball commentary, over predictions, fan chat &amp; AI insights.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void refetch()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-text-secondary hover:text-text-primary"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Refresh
        </button>
      </div>

      {isLoading && (
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="h-44 animate-pulse rounded-2xl border border-border bg-surface" />
          <div className="h-44 animate-pulse rounded-2xl border border-border bg-surface" />
        </div>
      )}

      {isError && (
        <div
          role="alert"
          className="rounded-xl border border-danger/40 bg-danger/10 p-5 text-sm text-danger"
        >
          <p className="font-semibold">Unable to load matches.</p>
          <p className="mt-1 text-xs text-text-secondary">
            Make sure the FastAPI backend is running on port 8000 and retry.
          </p>
          <button
            type="button"
            onClick={() => void refetch()}
            className="mt-3 rounded-lg bg-danger px-3 py-1.5 text-xs font-semibold text-bg"
          >
            Retry
          </button>
        </div>
      )}

      {!isLoading && !isError && matches.length === 0 && (
        <div className="rounded-xl border border-border bg-surface p-8 text-center text-sm text-text-secondary">
          No matches are available yet. Run the seed command or start the simulator worker.
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        {matches.map((match) => (
          <article
            key={match.id}
            className="flex flex-col justify-between rounded-2xl border border-border bg-surface p-5 transition-colors hover:border-accent/40"
          >
            <div>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-medium uppercase tracking-wider text-text-secondary">
                  {match.title}
                </span>
                <div className="flex items-center gap-2">
                  {match.simulated && (
                    <span className="rounded border border-info/40 bg-info/10 px-2 py-0.5 text-[10px] font-medium text-info">
                      Simulated
                    </span>
                  )}
                  {match.status === "live" ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-danger/20 px-2 py-0.5 text-[10px] font-bold uppercase text-danger">
                      <Radio className="h-2.5 w-2.5" aria-hidden="true" />
                      LIVE
                    </span>
                  ) : (
                    <span className="rounded-full bg-surface-raised px-2 py-0.5 text-[10px] font-semibold uppercase text-text-secondary">
                      {match.status}
                    </span>
                  )}
                </div>
              </div>

              <div className="text-base font-semibold text-text-primary">
                {match.team_a} <span className="text-text-secondary">vs</span> {match.team_b}
              </div>

              <div className="mt-3 flex items-baseline gap-2">
                <span className="tabular-nums text-3xl font-extrabold text-text-primary">
                  {match.total_runs}/{match.wickets}
                </span>
                <span className="tabular-nums text-sm text-text-secondary">
                  ({match.overs} ov)
                </span>
                <span className="tabular-nums ml-auto text-xs font-medium text-text-secondary">
                  CRR {formatRunRate(match.run_rate)}
                </span>
              </div>

              {match.target !== null && match.current_innings === 2 && (
                <p className="mt-2 text-xs text-accent">
                  Target {match.target} • Need {match.required_runs ?? 0} from{" "}
                  {match.balls_remaining ?? 0} balls
                </p>
              )}
              {match.result_summary && (
                <p className="mt-2 text-xs font-semibold text-accent">{match.result_summary}</p>
              )}
            </div>

            <Link
              to={`/matches/${encodeURIComponent(match.id)}`}
              className="mt-5 inline-flex items-center justify-center gap-2 rounded-xl bg-accent px-4 py-2.5 text-sm font-semibold text-bg transition-colors hover:bg-accent-strong"
            >
              <span>View Match Centre</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </article>
        ))}
      </div>
    </main>
  );
}
