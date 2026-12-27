export function formatOvers(legalBalls: number): string {
  const safe = Math.max(0, legalBalls);
  return `${Math.floor(safe / 6)}.${safe % 6}`;
}

export function formatRunRate(rate: number | null | undefined): string {
  if (rate === null || rate === undefined || Number.isNaN(rate)) return "0.00";
  return rate.toFixed(2);
}

export function formatTime(iso: string): string {
  try {
    return new Date(iso).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  } catch {
    return "";
  }
}

export function formatOverBall(overNumber: number, deliveryNumber: number): string {
  // Display 1-based over with physical delivery number inside that over
  return `${Math.max(0, overNumber - 1)}.${deliveryNumber}`;
}

export function tokenBadgeStyle(token: string): string {
  if (token === "W") {
    return "bg-danger/20 text-danger border-danger/50";
  }
  if (token === "6") {
    return "bg-accent/20 text-accent border-accent/50";
  }
  if (token === "4") {
    return "bg-info/20 text-info border-info/50";
  }
  if (token.includes("Wd") || token.includes("Nb")) {
    return "bg-warning/20 text-warning border-warning/50";
  }
  return "bg-surface-raised text-text-primary border-border";
}
