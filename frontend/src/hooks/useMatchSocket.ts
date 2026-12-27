import { useCallback, useEffect, useRef, useState } from "react";
import { api, getWsBaseUrl } from "../lib/api-client";
import type {
  BallEvent,
  ChatMessageItem,
  SocketEvent,
} from "../types/api";

export type ConnectionState = "connecting" | "connected" | "reconnecting" | "offline";

interface UseMatchSocketOptions {
  matchId: string;
  initialBalls: BallEvent[];
  onChatMessage?: (msg: ChatMessageItem) => void;
  onPredictionSettled?: () => void;
  onBallApplied?: (ball: BallEvent) => void;
}

export function useMatchSocket({
  matchId,
  initialBalls,
  onChatMessage,
  onPredictionSettled,
  onBallApplied,
}: UseMatchSocketOptions) {
  const [balls, setBalls] = useState<BallEvent[]>(initialBalls);
  const [connectionState, setConnectionState] = useState<ConnectionState>("connecting");
  const [lastUpdatedAt, setLastUpdatedAt] = useState<Date | null>(null);

  const lastContiguousSeqRef = useRef<number>(0);
  const ballsMapRef = useRef<Map<number, BallEvent>>(new Map());
  const repairingRef = useRef<boolean>(false);
  const wsRef = useRef<WebSocket | null>(null);
  const retryCountRef = useRef<number>(0);
  const retryTimerRef = useRef<number | null>(null);

  const onChatRef = useRef(onChatMessage);
  const onSettledRef = useRef(onPredictionSettled);
  const onBallRef = useRef(onBallApplied);
  onChatRef.current = onChatMessage;
  onSettledRef.current = onPredictionSettled;
  onBallRef.current = onBallApplied;

  const syncFromMap = useCallback(() => {
    const sorted = Array.from(ballsMapRef.current.values()).sort(
      (a, b) => a.seq - b.seq
    );
    // Advance contiguous cursor strictly without jumping gaps
    let cursor = lastContiguousSeqRef.current;
    while (ballsMapRef.current.has(cursor + 1)) {
      cursor += 1;
    }
    lastContiguousSeqRef.current = cursor;
    setBalls(sorted);
  }, []);

  // Seed initial REST balls
  useEffect(() => {
    if (initialBalls.length === 0) return;
    for (const b of initialBalls) {
      if (!ballsMapRef.current.has(b.seq)) {
        ballsMapRef.current.set(b.seq, b);
      }
    }
    syncFromMap();
    setLastUpdatedAt(new Date());
  }, [initialBalls, syncFromMap]);

  const repairGap = useCallback(async () => {
    if (repairingRef.current) return;
    repairingRef.current = true;
    try {
      const res = await api.getBallsSince(matchId, lastContiguousSeqRef.current);
      for (const b of res.balls) {
        ballsMapRef.current.set(b.seq, b);
      }
      syncFromMap();
      setLastUpdatedAt(new Date());
    } catch {
      // Will retry on next reconnect or gap
    } finally {
      repairingRef.current = false;
    }
  }, [matchId, syncFromMap]);

  const handleBall = useCallback(
    (ball: BallEvent) => {
      if (ballsMapRef.current.has(ball.seq)) {
        // Already applied — deduplicate
        return;
      }
      if (
        lastContiguousSeqRef.current > 0 &&
        ball.seq > lastContiguousSeqRef.current + 1
      ) {
        // Sequence gap detected — store and repair missing deliveries via REST
        ballsMapRef.current.set(ball.seq, ball);
        void repairGap();
        return;
      }
      ballsMapRef.current.set(ball.seq, ball);
      syncFromMap();
      setLastUpdatedAt(new Date());
      onBallRef.current?.(ball);
    },
    [repairGap, syncFromMap]
  );

  useEffect(() => {
    let unmounted = false;

    function connect() {
      if (unmounted) return;
      const since = lastContiguousSeqRef.current;
      const url = `${getWsBaseUrl()}/ws?matchId=${encodeURIComponent(matchId)}&since=${since}`;
      setConnectionState(retryCountRef.current === 0 ? "connecting" : "reconnecting");

      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        if (unmounted) return;
        retryCountRef.current = 0;
        setConnectionState("connected");
      };

      ws.onmessage = (event) => {
        if (unmounted) return;
        try {
          const data = JSON.parse(event.data) as SocketEvent;
          if (data.type === "ball") {
            handleBall(data);
          } else if (data.type === "commentary") {
            const existing = ballsMapRef.current.get(data.seq);
            if (existing) {
              ballsMapRef.current.set(data.seq, {
                ...existing,
                commentary: data.text,
              });
              syncFromMap();
            }
          } else if (data.type === "chat_message") {
            onChatRef.current?.(data.message);
          } else if (data.type === "prediction_settled") {
            onSettledRef.current?.();
          }
        } catch {
          // ignore malformed messages
        }
      };

      ws.onclose = () => {
        if (unmounted) return;
        setConnectionState("reconnecting");
        const delay = Math.min(10000, 1000 * 2 ** retryCountRef.current);
        retryCountRef.current += 1;
        retryTimerRef.current = window.setTimeout(connect, delay);
      };

      ws.onerror = () => {
        if (unmounted) return;
        ws.close();
      };
    }

    connect();

    return () => {
      unmounted = true;
      if (retryTimerRef.current !== null) {
        window.clearTimeout(retryTimerRef.current);
      }
      wsRef.current?.close();
    };
  }, [matchId, handleBall, syncFromMap]);

  return {
    balls,
    connectionState,
    lastUpdatedAt,
    lastContiguousSeq: lastContiguousSeqRef.current,
  };
}
