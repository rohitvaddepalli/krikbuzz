import { Trophy } from "lucide-react";
import { useAuthStore } from "../../stores/auth-store";
import type { LeaderboardEntry } from "../../types/api";

interface LeaderboardProps {
  entries: LeaderboardEntry[];
  loading?: boolean;
}

export function Leaderboard({ entries, loading = false }: LeaderboardProps) {
  const { user } = useAuthStore();

  return (
    <section
      aria-label="Prediction Leaderboard"
      className="rounded-xl border border-border bg-surface p-4"
    >
      <div className="mb-3 flex items-center gap-2">
        <Trophy className="h-4 w-4 text-warning" aria-hidden="true" />
        <h2 className="text-sm font-semibold text-text-primary">Leaderboard</h2>
      </div>

      {loading ? (
        <div className="space-y-2">
          <div className="h-9 animate-pulse rounded-lg bg-surface-raised" />
          <div className="h-9 animate-pulse rounded-lg bg-surface-raised" />
        </div>
      ) : entries.length === 0 ? (
        <p className="text-xs text-text-secondary">
          No settled predictions yet. Submit a prediction to claim the top spot!
        </p>
      ) : (
        <ul className="divide-y divide-border text-sm">
          {entries.map((entry) => {
            const isMe = user?.id === entry.user_id;
            return (
              <li
                key={entry.user_id}
                className={`flex items-center justify-between px-2 py-2.5 ${
                  isMe ? "rounded-lg bg-accent/10" : ""
                }`}
              >
                <div className="flex min-w-0 items-center gap-3">
                  <span
                    className={`tabular-nums inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                      entry.rank === 1
                        ? "bg-warning/20 text-warning"
                        : "bg-surface-raised text-text-secondary"
                    }`}
                  >
                    {entry.rank}
                  </span>
                  <div className="min-w-0">
                    <div className="truncate font-medium text-text-primary">
                      {entry.name}
                      {isMe && (
                        <span className="ml-1.5 text-[11px] font-semibold text-accent">(You)</span>
                      )}
                    </div>
                    <div className="text-[11px] text-text-secondary">
                      {entry.correct_predictions} exact
                    </div>
                  </div>
                </div>
                <span className="tabular-nums font-bold text-accent">{entry.points} pts</span>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
