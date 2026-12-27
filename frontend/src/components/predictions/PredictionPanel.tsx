import { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, Lock, Target } from "lucide-react";
import { api, ApiError } from "../../lib/api-client";
import { useAuthStore } from "../../stores/auth-store";
import type { MyPredictionsResponse, PredictionBucket } from "../../types/api";

const BUCKETS: { value: PredictionBucket; label: string; hint: string }[] = [
  { value: "0-5", label: "0–5 runs", hint: "Tight over" },
  { value: "6-10", label: "6–10 runs", hint: "Steady scoring" },
  { value: "11+", label: "11+ runs", hint: "Big over" },
];

interface PredictionPanelProps {
  matchId: string;
  data: MyPredictionsResponse | null;
  onSubmitted: () => void;
}

export function PredictionPanel({ matchId, data, onSubmitted }: PredictionPanelProps) {
  const { token, user } = useAuthStore();
  const [selected, setSelected] = useState<PredictionBucket | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const targetInnings = data?.target_innings ?? 1;
  const targetOver = data?.target_over ?? 1;

  const existingForTarget = data?.predictions.find(
    (p) => p.innings === targetInnings && p.over === targetOver
  );

  const handleSubmit = async () => {
    if (!token || !selected) return;
    setSubmitting(true);
    setError(null);
    setSuccess(null);
    try {
      await api.submitPrediction(
        matchId,
        { innings: targetInnings, over: targetOver, bucket: selected },
        token
      );
      setSuccess(`Prediction saved: ${selected} runs for Over ${targetOver}`);
      setSelected(null);
      onSubmitted();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit prediction.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section
      aria-label="Over Predictions"
      className="rounded-xl border border-border bg-surface p-4"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Target className="h-4 w-4 text-accent" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-text-primary">Predict Over Runs</h2>
        </div>
        <span className="rounded border border-border bg-surface-raised px-2 py-0.5 text-xs font-medium text-text-secondary">
          Inn {targetInnings} • Over {targetOver}
        </span>
      </div>

      {!user ? (
        <div className="rounded-lg border border-border bg-surface-raised p-4 text-sm text-text-secondary">
          <p className="mb-2">Sign in to predict runs in upcoming overs and climb the leaderboard.</p>
          <Link
            to="/login"
            className="inline-flex rounded-lg bg-accent px-3 py-1.5 text-xs font-semibold text-bg hover:bg-accent-strong"
          >
            Login to Predict
          </Link>
        </div>
      ) : existingForTarget ? (
        <div className="rounded-lg border border-accent/40 bg-accent/10 p-3 text-sm text-text-primary">
          <div className="flex items-center gap-2 font-semibold text-accent">
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            <span>Prediction Submitted</span>
          </div>
          <p className="mt-1 text-xs text-text-secondary">
            You picked <strong className="text-text-primary">{existingForTarget.bucket} runs</strong>{" "}
            for Innings {existingForTarget.innings}, Over {existingForTarget.over}. Points settle
            automatically when the over completes (10 exact / 3 adjacent / 0 otherwise).
          </p>
        </div>
      ) : (
        <>
          <p className="mb-3 text-xs text-text-secondary">
            Exact match: <strong className="text-accent">10 pts</strong> • Adjacent:{" "}
            <strong className="text-text-primary">3 pts</strong> • Locks when Over {targetOver}{" "}
            begins.
          </p>

          <div className="grid grid-cols-3 gap-2">
            {BUCKETS.map((b) => {
              const isSelected = selected === b.value;
              return (
                <button
                  key={b.value}
                  type="button"
                  disabled={submitting}
                  aria-pressed={isSelected}
                  onClick={() => {
                    setSelected(b.value);
                    setError(null);
                  }}
                  className={`rounded-xl border px-2 py-3 text-center transition-colors ${
                    isSelected
                      ? "border-accent bg-accent/15 text-accent"
                      : "border-border bg-surface-raised text-text-primary hover:border-text-secondary"
                  }`}
                >
                  <div className="text-sm font-bold">{b.label}</div>
                  <div className="mt-0.5 text-[11px] text-text-secondary">{b.hint}</div>
                </button>
              );
            })}
          </div>

          <button
            type="button"
            disabled={!selected || submitting}
            onClick={handleSubmit}
            className="mt-3 w-full rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-bg transition-colors hover:bg-accent-strong disabled:cursor-not-allowed disabled:opacity-50"
          >
            {submitting ? "Submitting..." : `Lock In Prediction for Over ${targetOver}`}
          </button>
        </>
      )}

      {error && (
        <div
          role="alert"
          className="mt-3 flex items-center gap-2 rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger"
        >
          <Lock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div
          role="status"
          className="mt-3 rounded-lg border border-accent/40 bg-accent/10 px-3 py-2 text-xs text-accent"
        >
          {success}
        </div>
      )}

      {data && data.predictions.length > 0 && (
        <div className="mt-4 border-t border-border pt-3">
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-text-secondary">
            Your Recent Predictions
          </h3>
          <ul className="space-y-1.5 text-xs">
            {data.predictions.slice(0, 5).map((p) => (
              <li
                key={p.id}
                className="flex items-center justify-between rounded-lg bg-surface-raised px-3 py-2"
              >
                <span className="text-text-secondary">
                  Inn {p.innings} • Ov {p.over}:{" "}
                  <strong className="text-text-primary">{p.bucket}</strong>
                </span>
                {p.status === "settled" ? (
                  <span
                    className={`tabular-nums font-bold ${
                      p.points === 10
                        ? "text-accent"
                        : p.points === 3
                          ? "text-warning"
                          : "text-text-secondary"
                    }`}
                  >
                    +{p.points ?? 0} pts
                  </span>
                ) : (
                  <span className="text-info">Pending</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
