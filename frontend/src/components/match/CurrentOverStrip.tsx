import type { BallEvent } from "../../types/api";
import { tokenBadgeStyle } from "../../lib/format-cricket";

interface CurrentOverStripProps {
  balls: BallEvent[];
  currentInnings: number;
}

export function CurrentOverStrip({ balls, currentInnings }: CurrentOverStripProps) {
  const inningsBalls = balls.filter((b) => b.innings === currentInnings);
  const latestOver =
    inningsBalls.length > 0 ? inningsBalls[inningsBalls.length - 1].over_number : 1;
  const overBalls = inningsBalls.filter((b) => b.over_number === latestOver);

  return (
    <section
      aria-label="Current Over Deliveries"
      className="rounded-xl border border-border bg-surface p-4"
    >
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-text-secondary">
          Over {latestOver} Summary
        </h2>
        <span className="tabular-nums text-xs text-text-secondary">
          {overBalls.reduce((sum, b) => sum + b.total_runs, 0)} runs
        </span>
      </div>

      {overBalls.length === 0 ? (
        <p className="text-sm text-text-secondary">Waiting for the first delivery...</p>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          {overBalls.map((ball) => (
            <span
              key={ball.seq}
              title={`Over ${ball.over_number}.${ball.delivery_number}: ${ball.commentary ?? ""}`}
              aria-label={`Ball ${ball.delivery_number}: ${ball.wicket ? "Wicket" : `${ball.total_runs} runs`}`}
              className={`tabular-nums inline-flex h-9 min-w-[2.25rem] items-center justify-center rounded-full border px-2 text-xs font-bold ${tokenBadgeStyle(ball.token)}`}
            >
              {ball.token}
            </span>
          ))}
        </div>
      )}
    </section>
  );
}
