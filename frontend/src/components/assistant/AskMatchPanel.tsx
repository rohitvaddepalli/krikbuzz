import { useState, type FormEvent } from "react";
import { Send, Sparkles } from "lucide-react";
import { api, ApiError } from "../../lib/api-client";

const QUICK_PROMPTS = [
  "What is the current score?",
  "Who is batting?",
  "Who is the top scorer?",
  "What is the current run rate?",
];

interface AskMatchPanelProps {
  matchId: string;
}

export function AskMatchPanel({ matchId }: AskMatchPanelProps) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<string | null>(null);
  const [lastQuestion, setLastQuestion] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const ask = async (q: string) => {
    const cleaned = q.trim();
    if (!cleaned || loading) return;
    setLoading(true);
    setError(null);
    setLastQuestion(cleaned);
    try {
      const res = await api.askMatch(matchId, cleaned);
      setAnswer(res.answer);
      setQuestion("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not get an answer right now.");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void ask(question);
  };

  return (
    <section
      aria-label="Ask the Match AI Assistant"
      className="rounded-xl border border-border bg-surface p-4"
    >
      <div className="mb-2 flex items-center gap-2">
        <Sparkles className="h-4 w-4 text-info" aria-hidden="true" />
        <h2 className="text-sm font-semibold text-text-primary">Ask the Match</h2>
        <span className="rounded border border-info/30 bg-info/10 px-1.5 py-0.5 text-[10px] font-medium text-info">
          AI
        </span>
      </div>
      <p className="mb-3 text-xs text-text-secondary">
        Grounded strictly in stored match facts. Never invents stats.
      </p>

      <div className="mb-3 flex flex-wrap gap-1.5">
        {QUICK_PROMPTS.map((p) => (
          <button
            key={p}
            type="button"
            disabled={loading}
            onClick={() => void ask(p)}
            className="rounded-full border border-border bg-surface-raised px-2.5 py-1 text-[11px] text-text-secondary transition-colors hover:border-info/50 hover:text-text-primary disabled:opacity-50"
          >
            {p}
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="flex gap-2">
        <label htmlFor="ask-input" className="sr-only">
          Ask a question about the match
        </label>
        <input
          id="ask-input"
          type="text"
          maxLength={400}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about score, run rate, batters..."
          className="flex-1 rounded-lg border border-border bg-bg px-3 py-2 text-xs text-text-primary placeholder:text-text-secondary/60"
        />
        <button
          type="submit"
          disabled={!question.trim() || loading}
          aria-label="Ask question"
          className="inline-flex items-center justify-center rounded-lg bg-info px-3 py-2 text-xs font-semibold text-bg transition-opacity hover:opacity-90 disabled:opacity-50"
        >
          <Send className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </form>

      {loading && (
        <p className="mt-3 text-xs text-text-secondary">Checking stored match data...</p>
      )}

      {error && (
        <div
          role="alert"
          className="mt-3 rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger"
        >
          {error}
        </div>
      )}

      {answer && !loading && (
        <div className="mt-3 rounded-lg border border-info/30 bg-surface-raised p-3 text-xs">
          {lastQuestion && (
            <div className="mb-1 text-[11px] text-text-secondary">Q: {lastQuestion}</div>
          )}
          <div className="font-medium leading-relaxed text-text-primary">{answer}</div>
        </div>
      )}
    </section>
  );
}
