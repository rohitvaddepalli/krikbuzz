import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { MessageSquare, Send, ShieldAlert } from "lucide-react";
import { api, ApiError } from "../../lib/api-client";
import { formatTime } from "../../lib/format-cricket";
import { useAuthStore } from "../../stores/auth-store";
import type { ChatMessageItem } from "../../types/api";

interface FanChatPanelProps {
  matchId: string;
  messages: ChatMessageItem[];
  onMessageAccepted: (msg: ChatMessageItem) => void;
}

export function FanChatPanel({
  matchId,
  messages,
  onMessageAccepted,
}: FanChatPanelProps) {
  const { token, user } = useAuthStore();
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const cleaned = text.trim();
    if (!cleaned || !token || sending) return;

    setSending(true);
    setError(null);
    try {
      const res = await api.postChat(matchId, cleaned, token);
      onMessageAccepted(res.message);
      setText("");
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 422) {
          setError(`Blocked by moderation: ${err.message}`);
        } else if (err.status === 429) {
          setError("Rate limit reached (max 5 messages per 10 seconds). Please slow down.");
        } else {
          setError(err.message);
        }
      } else {
        setError("Failed to send message.");
      }
    } finally {
      setSending(false);
    }
  };

  return (
    <section
      aria-label="Fan Chat"
      className="flex flex-col rounded-xl border border-border bg-surface"
    >
      <div className="flex items-center justify-between border-b border-border px-4 py-3">
        <div className="flex items-center gap-2">
          <MessageSquare className="h-4 w-4 text-accent" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-text-primary">Fan Chat</h2>
        </div>
        <span className="text-[11px] text-text-secondary">AI Moderated • 5 msg / 10s</span>
      </div>

      <div className="max-h-72 min-h-[180px] flex-1 space-y-2.5 overflow-y-auto p-4">
        {messages.length === 0 ? (
          <p className="py-8 text-center text-xs text-text-secondary">
            No messages yet. Start the conversation!
          </p>
        ) : (
          messages.map((msg) => (
            <div key={msg.id} className="rounded-lg bg-surface-raised px-3 py-2 text-sm">
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-xs font-semibold text-accent">{msg.user.name}</span>
                <span className="tabular-nums text-[10px] text-text-secondary">
                  {formatTime(msg.created_at)}
                </span>
              </div>
              <p className="mt-0.5 break-words text-text-primary">{msg.text}</p>
            </div>
          ))
        )}
      </div>

      <div className="border-t border-border p-3">
        {error && (
          <div
            role="alert"
            className="mb-2 flex items-center gap-2 rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger"
          >
            <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {user ? (
          <form onSubmit={handleSubmit} className="flex gap-2">
            <label htmlFor="chat-input" className="sr-only">
              Chat message
            </label>
            <input
              id="chat-input"
              type="text"
              maxLength={500}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Share your reaction..."
              className="flex-1 rounded-lg border border-border bg-bg px-3 py-2 text-sm text-text-primary placeholder:text-text-secondary/60"
            />
            <button
              type="submit"
              disabled={!text.trim() || sending}
              aria-label="Send message"
              className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-3.5 py-2 text-sm font-semibold text-bg transition-colors hover:bg-accent-strong disabled:opacity-50"
            >
              <Send className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">Send</span>
            </button>
          </form>
        ) : (
          <div className="flex items-center justify-between gap-2 text-xs text-text-secondary">
            <span>Sign in to join the live chat.</span>
            <Link
              to="/login"
              className="rounded-lg bg-accent px-3 py-1.5 font-semibold text-bg hover:bg-accent-strong"
            >
              Login
            </Link>
          </div>
        )}
      </div>
    </section>
  );
}
