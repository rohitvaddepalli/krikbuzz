from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Any

import redis.asyncio as redis_async
from app.core.config import get_settings
from app.events.bus import CHANNEL_PREFIX
from fastapi import WebSocket

logger = logging.getLogger(__name__)


@dataclass(eq=False)
class ClientConnection:
    websocket: WebSocket
    match_id: str
    queue: asyncio.Queue[dict[str, Any]]
    last_sent_seq: int = 0
    buffering: bool = True
    buffer: list[dict[str, Any]] = field(default_factory=list)
    sender_task: asyncio.Task[None] | None = None
    closed: bool = False


class WebSocketManager:
    """Manages per-match rooms with bounded per-client queues and Redis fan-out."""

    def __init__(self) -> None:
        self._rooms: dict[str, set[ClientConnection]] = {}
        self._redis_task: asyncio.Task[None] | None = None
        self._stopping = False

    def register(self, websocket: WebSocket, match_id: str, since: int) -> ClientConnection:
        queue_size = get_settings().ws_client_queue_size
        conn = ClientConnection(
            websocket=websocket,
            match_id=match_id,
            queue=asyncio.Queue(maxsize=queue_size),
            last_sent_seq=since,
            buffering=True,
        )
        self._rooms.setdefault(match_id, set()).add(conn)
        return conn

    def unregister(self, conn: ClientConnection) -> None:
        conn.closed = True
        room = self._rooms.get(conn.match_id)
        if room:
            room.discard(conn)
            if not room:
                self._rooms.pop(conn.match_id, None)
        if conn.sender_task and not conn.sender_task.done():
            conn.sender_task.cancel()

    async def start_sender(self, conn: ClientConnection) -> None:
        async def _sender() -> None:
            try:
                while not conn.closed:
                    event = await conn.queue.get()
                    if event.get("type") == "ball":
                        seq = int(event.get("seq", 0))
                        if seq <= conn.last_sent_seq:
                            continue
                        conn.last_sent_seq = seq
                    await conn.websocket.send_json(event)
            except asyncio.CancelledError:
                pass
            except Exception:
                conn.closed = True

        conn.sender_task = asyncio.create_task(_sender())

    def enqueue_event(self, conn: ClientConnection, event: dict[str, Any]) -> bool:
        """Enqueue event without blocking. Returns False if slow client overflowed."""
        if conn.closed:
            return False
        if conn.buffering:
            # Cap buffer to prevent unbounded memory during long replay
            if len(conn.buffer) >= get_settings().ws_client_queue_size * 4:
                conn.closed = True
                return False
            conn.buffer.append(event)
            return True
        try:
            conn.queue.put_nowait(event)
            return True
        except asyncio.QueueFull:
            logger.warning(
                "Disconnecting slow WebSocket client",
                extra={"match_id": conn.match_id},
            )
            conn.closed = True
            return False

    def broadcast(self, match_id: str, event: dict[str, Any]) -> None:
        room = self._rooms.get(match_id)
        if not room:
            return
        stale: list[ClientConnection] = []
        for conn in list(room):
            if not self.enqueue_event(conn, event):
                stale.append(conn)
        for conn in stale:
            self.unregister(conn)

    async def flush_buffer_and_go_live(
        self, conn: ClientConnection, high_water_mark: int
    ) -> None:
        """Drain buffered live events with seq > high_water_mark in ascending order."""
        buffered = conn.buffer
        conn.buffer = []
        conn.buffering = False

        ball_events: list[dict[str, Any]] = []
        other_events: list[dict[str, Any]] = []
        for evt in buffered:
            if evt.get("type") == "ball":
                seq = int(evt.get("seq", 0))
                if seq > high_water_mark and seq > conn.last_sent_seq:
                    ball_events.append(evt)
            else:
                other_events.append(evt)

        ball_events.sort(key=lambda e: int(e.get("seq", 0)))
        seen: set[int] = set()
        for evt in ball_events:
            seq = int(evt["seq"])
            if seq in seen:
                continue
            seen.add(seq)
            await conn.websocket.send_json(evt)
            conn.last_sent_seq = seq

        for evt in other_events:
            await conn.websocket.send_json(evt)

    async def start_redis_listener(self) -> None:
        if self._redis_task is not None and not self._redis_task.done():
            return
        self._stopping = False
        self._redis_task = asyncio.create_task(self._redis_listen_loop())

    async def stop_redis_listener(self) -> None:
        self._stopping = True
        if self._redis_task is not None:
            self._redis_task.cancel()
            try:
                await self._redis_task
            except asyncio.CancelledError:
                pass
            self._redis_task = None

    async def _redis_listen_loop(self) -> None:
        settings = get_settings()
        while not self._stopping:
            client: redis_async.Redis | None = None
            pubsub = None
            try:
                client = redis_async.from_url(
                    settings.redis_url,
                    encoding="utf-8",
                    decode_responses=True,
                    socket_connect_timeout=2.0,
                )
                pubsub = client.pubsub()
                await pubsub.psubscribe(f"{CHANNEL_PREFIX}*")
                logger.info("WebSocketManager subscribed to Redis Pub/Sub")
                async for message in pubsub.listen():
                    if self._stopping:
                        break
                    if message.get("type") != "pmessage":
                        continue
                    channel = str(message.get("channel", ""))
                    if not channel.startswith(CHANNEL_PREFIX):
                        continue
                    match_id = channel[len(CHANNEL_PREFIX) :]
                    raw_data = message.get("data")
                    if not isinstance(raw_data, str):
                        continue
                    try:
                        event = json.loads(raw_data)
                    except json.JSONDecodeError:
                        continue
                    self.broadcast(match_id, event)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning(
                    "Redis Pub/Sub listener error; retrying",
                    extra={"error": str(exc)},
                )
                await asyncio.sleep(2.0)
            finally:
                if pubsub is not None:
                    try:
                        await pubsub.aclose()
                    except Exception:
                        pass
                if client is not None:
                    try:
                        await client.aclose()
                    except Exception:
                        pass


ws_manager = WebSocketManager()
