import { useCallback, useEffect, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api-client";
import { useAuthStore } from "../stores/auth-store";
import { useMatchSocket } from "../hooks/useMatchSocket";
import { ScoreboardCard } from "../components/match/ScoreboardCard";
import { CurrentOverStrip } from "../components/match/CurrentOverStrip";
import { BallFeed } from "../components/match/BallFeed";
import { PredictionPanel } from "../components/predictions/PredictionPanel";
import { Leaderboard } from "../components/predictions/Leaderboard";
import { FanChatPanel } from "../components/chat/FanChatPanel";
import { AskMatchPanel } from "../components/assistant/AskMatchPanel";
import type { BallEvent, ChatMessageItem, MatchSummary } from "../types/api";

type TabId = "overview" | "predictions" | "chat";

export function MatchCentrePage() {
  const { id = "demo" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = (searchParams.get("tab") as TabId) || "overview";
  const [activeTab, setActiveTab] = useState<TabId>(
    ["overview", "predictions", "chat"].includes(initialTab) ? initialTab : "overview"
  );
  const [chatMessages, setChatMessages] = useState<ChatMessageItem[]>([]);
  const [liveMatch, setLiveMatch] = useState<MatchSummary | null>(null);
  const [simLoading, setSimLoading] = useState(false);

  const { user, token } = useAuthStore();
  const queryClient = useQueryClient();

  const matchQuery = useQuery({
    queryKey: ["match", id],
    queryFn: () => api.getMatch(id),
    refetchInterval: 10000,
  });

  const ballsQuery = useQuery({
    queryKey: ["balls", id],
    queryFn: () => api.getBallsSince(id, 0),
    staleTime: Infinity,
  });

  const leaderboardQuery = useQuery({
    queryKey: ["leaderboard", id],
    queryFn: () => api.getLeaderboard(id),
    refetchInterval: 8000,
  });

  const myPredsQuery = useQuery({
    queryKey: ["my-predictions", id, user?.id],
    queryFn: () => api.getMyPredictions(id, token!),
    enabled: Boolean(token),
    refetchInterval: 6000,
  });

  const chatQuery = useQuery({
    queryKey: ["chat", id],
    queryFn: () => api.getChatHistory(id),
  });

  useEffect(() => {
    if (matchQuery.data) {
      setLiveMatch(matchQuery.data);
    }
  }, [matchQuery.data]);

  useEffect(() => {
    if (chatQuery.data?.messages) {
      setChatMessages(chatQuery.data.messages);
    }
  }, [chatQuery.data]);

  const appendChatMessage = useCallback((msg: ChatMessageItem) => {
    setChatMessages((prev) => {
      if (prev.some((m) => m.id === msg.id)) return prev;
      return [...prev, msg];
    });
  }, []);

  const handleBallApplied = useCallback(
    (ball: BallEvent) => {
      setLiveMatch((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          total_runs: ball.score.runs,
          wickets: ball.score.wickets,
          legal_balls: ball.score.legal_balls,
          overs: ball.score.overs,
          run_rate: ball.score.run_rate,
          current_innings: ball.match_state?.current_innings ?? ball.innings,
          status: ball.match_state?.status ?? prev.status,
          target: ball.match_state?.target ?? prev.target,
          current_batter_a: ball.match_state?.current_batter_a ?? prev.current_batter_a,
          current_batter_b: ball.match_state?.current_batter_b ?? prev.current_batter_b,
          striker_index: ball.match_state?.striker_index ?? prev.striker_index,
          current_bowler: ball.match_state?.current_bowler ?? prev.current_bowler,
          result_summary: ball.match_state?.result_summary ?? prev.result_summary,
          last_seq: Math.max(prev.last_seq, ball.seq),
        };
      });
      if (ball.is_legal && ball.score.legal_balls % 6 === 0) {
        void queryClient.invalidateQueries({ queryKey: ["leaderboard", id] });
        void queryClient.invalidateQueries({ queryKey: ["my-predictions", id] });
        void queryClient.invalidateQueries({ queryKey: ["match", id] });
      }
    },
    [id, queryClient]
  );

  const handlePredictionSettled = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ["leaderboard", id] });
    void queryClient.invalidateQueries({ queryKey: ["my-predictions", id] });
  }, [id, queryClient]);

  const { balls, connectionState, lastUpdatedAt } = useMatchSocket({
    matchId: id,
    initialBalls: ballsQuery.data?.balls ?? [],
    onChatMessage: appendChatMessage,
    onPredictionSettled: handlePredictionSettled,
    onBallApplied: handleBallApplied,
  });

  const handleSimulateControl = async (action: "pause" | "resume") => {
    if (!token) return;
    setSimLoading(true);
    try {
      await api.simulateControl(id, action, token);
      void matchQuery.refetch();
    } finally {
      setSimLoading(false);
    }
  };

  const selectTab = (tab: TabId) => {
    setActiveTab(tab);
    setSearchParams(tab === "overview" ? {} : { tab });
  };

  if (matchQuery.isLoading && !liveMatch) {
    return (
      <main className="mx-auto max-w-7xl space-y-4 px-4 py-6">
        <div className="h-48 animate-pulse rounded-2xl border border-border bg-surface" />
        <div className="h-20 animate-pulse rounded-xl border border-border bg-surface" />
        <div className="h-72 animate-pulse rounded-xl border border-border bg-surface" />
      </main>
    );
  }

  if (matchQuery.isError && !liveMatch) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-12">
        <div
          role="alert"
          className="rounded-xl border border-danger/40 bg-danger/10 p-6 text-center"
        >
          <h1 className="text-lg font-bold text-danger">Match not found or unavailable</h1>
          <p className="mt-1 text-sm text-text-secondary">
            Could not load match &quot;{id}&quot;. Ensure the backend server is running.
          </p>
          <button
            type="button"
            onClick={() => void matchQuery.refetch()}
            className="mt-4 rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-bg"
          >
            Retry
          </button>
        </div>
      </main>
    );
  }

  if (!liveMatch) return null;

  return (
    <main className="mx-auto max-w-7xl space-y-5 px-4 py-5">
      <ScoreboardCard
        match={liveMatch}
        connectionState={connectionState}
        lastUpdatedAt={lastUpdatedAt}
        isAdmin={user?.role === "admin"}
        onSimulateControl={handleSimulateControl}
        simLoading={simLoading}
      />

      {/* Mobile tab bar */}
      <div
        role="tablist"
        aria-label="Match sections"
        className="flex gap-2 border-b border-border pb-2 lg:hidden"
      >
        {(
          [
            { id: "overview", label: "Overview" },
            { id: "predictions", label: "Predictions" },
            { id: "chat", label: "Chat" },
          ] as { id: TabId; label: string }[]
        ).map((tab) => (
          <button
            key={tab.id}
            role="tab"
            type="button"
            aria-selected={activeTab === tab.id}
            onClick={() => selectTab(tab.id)}
            className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-colors ${
              activeTab === tab.id
                ? "bg-accent text-bg"
                : "bg-surface text-text-secondary hover:text-text-primary"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Desktop two-column layout; mobile respects active tab */}
      <div className="grid gap-5 lg:grid-cols-12">
        <div
          className={`space-y-5 lg:col-span-8 ${
            activeTab === "overview" ? "block" : "hidden lg:block"
          }`}
        >
          <CurrentOverStrip balls={balls} currentInnings={liveMatch.current_innings} />
          <BallFeed balls={balls} />
          <div className="hidden lg:block">
            <FanChatPanel
              matchId={id}
              messages={chatMessages}
              onMessageAccepted={appendChatMessage}
            />
          </div>
        </div>

        <aside
          className={`space-y-5 lg:col-span-4 ${
            activeTab === "predictions" ? "block" : "hidden lg:block"
          }`}
        >
          <PredictionPanel
            matchId={id}
            data={myPredsQuery.data ?? null}
            onSubmitted={() => {
              void myPredsQuery.refetch();
            }}
          />
          <Leaderboard
            entries={leaderboardQuery.data?.leaderboard ?? []}
            loading={leaderboardQuery.isLoading}
          />
          <AskMatchPanel matchId={id} />
        </aside>

        {/* Mobile Chat & Ask tab */}
        <div className={`space-y-5 lg:hidden ${activeTab === "chat" ? "block" : "hidden"}`}>
          <FanChatPanel
            matchId={id}
            messages={chatMessages}
            onMessageAccepted={appendChatMessage}
          />
          <AskMatchPanel matchId={id} />
        </div>
      </div>
    </main>
  );
}
