import { Sparkles } from "lucide-react";
import type { BallEvent } from "../../types/api";
import { formatOverBall, tokenBadgeStyle } from "../../lib/format-cricket";

interface BallFeedProps {
  balls: BallEvent[];
}

export function BallFeed({ balls }: BallFeedProps) {
  const ordered = [...balls].sort((a, b) => b.seq - a.seq).slice(0, 60);

  return (
    <section
      aria-label="Ball-by-ball commentary"
      className="rounded-xl border border-border bg-surface"
    >
      <div className="flex items-center justify-between border-b border-border px-4 py-3">
        <h2 className="text-sm font-semibold text-text-primary">Ball-by-Ball Feed</h2>
        <span className="tabular-nums text-xs text-text-secondary">
          {balls.length} deliveries
        </span>
      </div>

      {ordered.length === 0 ? (
        <div className="p-6 text-center text-sm text-text-secondary">
          No deliveries recorded yet. The simulator will stream balls shortly.
        </div>
      ) : (
        <ul className="divide-y divide-border">
          {ordered.map((ball, index) => (
            <li
              key={ball.seq}
              className={`flex gap-3 px-4 py-3 transition-colors ${
                index === 0 ? "bg-surface-raised/60" : ""
              }`}
            >
              <div className="flex w-12 shrink-0 flex-col items-center gap-1 pt-0.5">
                <span className="tabular-nums text-xs font-semibold text-text-secondary">
                  {formatOverBall(ball.over_number, ball.delivery_number)}
                </span>
                <span
                  className={`tabular-nums inline-flex h-7 min-w-[1.75rem] items-center justify-center rounded-full border px-1.5 text-xs font-bold ${tokenBadgeStyle(ball.token)}`}
                >
                  {ball.token}
                </span>
              </div>

              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-text-secondary">
                  <span className="font-semibold text-text-primary">
                    {ball.bowler_name} to {ball.batter_name}
                  </span>
                  {ball.wicket && (
                    <span className="font-semibold uppercase text-danger">
                      • Wicket ({ball.dismissal_type?.replace("_", " ") ?? "out"})
                    </span>
                  )}
                  {!ball.wicket && ball.extra_type && (
                    <span className="font-medium text-warning">
                      • {ball.extra_type.replace("_", " ")} (+{ball.extras})
                    </span>
                  )}
                </div>

                <p className="mt-1 text-sm leading-relaxed text-text-primary">
                  {ball.commentary ?? `${ball.total_runs} run(s) scored.`}
                </p>

                <div className="mt-1 flex items-center gap-3 text-[11px] text-text-secondary">
                  <span className="tabular-nums">
                    Score: {ball.score.runs}/{ball.score.wickets} ({ball.score.overs})
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Sparkles className="h-3 w-3 text-info" aria-hidden="true" />
                    AI Commentary
                  </span>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
