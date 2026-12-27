import { AlertTriangle, CheckCircle2, RefreshCw, WifiOff } from "lucide-react";
import type { ConnectionState } from "../../hooks/useMatchSocket";

interface ConnectionStatusProps {
  state: ConnectionState;
  lastUpdatedAt: Date | null;
}

export function ConnectionStatus({ state, lastUpdatedAt }: ConnectionStatusProps) {
  if (state === "connected") {
    return (
      <div
        className="inline-flex items-center gap-1.5 rounded-full border border-accent/40 bg-accent/10 px-2.5 py-1 text-xs font-medium text-accent"
        role="status"
      >
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        <span>Live Feed Connected</span>
      </div>
    );
  }

  if (state === "connecting") {
    return (
      <div
        className="inline-flex items-center gap-1.5 rounded-full border border-info/40 bg-info/10 px-2.5 py-1 text-xs font-medium text-info"
        role="status"
      >
        <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
        <span>Connecting...</span>
      </div>
    );
  }

  if (state === "reconnecting") {
    return (
      <div
        className="inline-flex items-center gap-1.5 rounded-full border border-warning/40 bg-warning/10 px-2.5 py-1 text-xs font-medium text-warning"
        role="alert"
      >
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        <span>
          Reconnecting{lastUpdatedAt ? ` (last update ${lastUpdatedAt.toLocaleTimeString()})` : "..."}
        </span>
      </div>
    );
  }

  return (
    <div
      className="inline-flex items-center gap-1.5 rounded-full border border-danger/40 bg-danger/10 px-2.5 py-1 text-xs font-medium text-danger"
      role="alert"
    >
      <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
      <span>Offline — Showing last known score</span>
    </div>
  );
}
