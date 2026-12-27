import type {
  AuthResponse,
  BallEvent,
  ChatMessageItem,
  LeaderboardEntry,
  MatchSummary,
  MyPredictionsResponse,
  PredictionBucket,
  PredictionItem,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export function getWsBaseUrl(): string {
  const configured = import.meta.env.VITE_WS_BASE_URL as string | undefined;
  if (configured) return configured.replace(/\/$/, "");
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}`;
}

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    let code: string | undefined;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
      else if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
        detail = String(body.detail[0].msg);
      }
      if (typeof body?.code === "string") code = body.code;
    } catch {
      // ignore non-json error bodies
    }
    throw new ApiError(detail, res.status, code);
  }

  return res.json() as Promise<T>;
}

export const api = {
  signup: (email: string, password: string, name: string) =>
    request<AuthResponse>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify({ email, password, name }),
    }),

  login: (email: string, password: string) =>
    request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  getMatches: () => request<{ matches: MatchSummary[] }>("/api/matches"),

  getMatch: (matchId: string) =>
    request<MatchSummary>(`/api/matches/${encodeURIComponent(matchId)}`),

  getBallsSince: (matchId: string, since: number) =>
    request<{ balls: BallEvent[] }>(
      `/api/matches/${encodeURIComponent(matchId)}/balls?since=${since}`
    ),

  getLeaderboard: (matchId: string) =>
    request<{ match_id: string; leaderboard: LeaderboardEntry[] }>(
      `/api/matches/${encodeURIComponent(matchId)}/leaderboard`
    ),

  getMyPredictions: (matchId: string, token: string) =>
    request<MyPredictionsResponse>(
      `/api/matches/${encodeURIComponent(matchId)}/predictions/me`,
      {},
      token
    ),

  submitPrediction: (
    matchId: string,
    payload: { innings: number; over: number; bucket: PredictionBucket },
    token: string
  ) =>
    request<PredictionItem>(
      `/api/matches/${encodeURIComponent(matchId)}/predictions`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      token
    ),

  getChatHistory: (matchId: string) =>
    request<{ messages: ChatMessageItem[] }>(
      `/api/matches/${encodeURIComponent(matchId)}/chat?limit=50`
    ),

  postChat: (matchId: string, text: string, token: string) =>
    request<{ message: ChatMessageItem }>(
      `/api/matches/${encodeURIComponent(matchId)}/chat`,
      {
        method: "POST",
        body: JSON.stringify({ text }),
      },
      token
    ),

  askMatch: (matchId: string, question: string) =>
    request<{ answer: string }>(
      `/api/matches/${encodeURIComponent(matchId)}/ask`,
      {
        method: "POST",
        body: JSON.stringify({ question }),
      }
    ),

  simulateControl: (
    matchId: string,
    action: "status" | "pause" | "resume",
    token: string
  ) =>
    request<{
      match_id: string;
      simulator: "running" | "paused";
      last_seq: number;
      match_status: string;
    }>(
      `/api/matches/${encodeURIComponent(matchId)}/simulate`,
      {
        method: "POST",
        body: JSON.stringify({ action }),
      },
      token
    ),
};
