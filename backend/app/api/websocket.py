from __future__ import annotations

import logging

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.models.entities import Ball, BallCommentary, Match
from app.services.matches.service import ball_to_response
from app.websocket.manager import ws_manager
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])


def _origin_allowed(origin: str | None) -> bool:
    if not origin:
        # Non-browser clients (e.g., load testers, curl, pytest) omit Origin
        return True
    allowed = get_settings().cors_origin_list
    if "*" in allowed:
        return True
    return origin in allowed


@router.websocket("/ws")
async def match_websocket(
    websocket: WebSocket,
    matchId: str = Query(..., min_length=1, max_length=64),
    since: int = Query(default=0, ge=0),
) -> None:
    origin = websocket.headers.get("origin")
    if not _origin_allowed(origin):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Origin not allowed")
        return

    factory = get_session_factory()
    async with factory() as db:
        match_row = (
            await db.execute(select(Match.id, Match.last_seq).where(Match.id == matchId))
        ).first()
        if match_row is None:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Unknown match")
            return

    await websocket.accept()
    # Register BEFORE capturing high-water mark so no live event falls into the gap
    conn = ws_manager.register(websocket, matchId, since=since)

    try:
        async with factory() as db:
            hwm_res = await db.execute(select(Match.last_seq).where(Match.id == matchId))
            high_water_mark = int(hwm_res.scalar_one_or_none() or 0)

            replay_stmt = (
                select(Ball, BallCommentary.content)
                .outerjoin(BallCommentary, BallCommentary.ball_id == Ball.id)
                .where(
                    Ball.match_id == matchId,
                    Ball.seq > since,
                    Ball.seq <= high_water_mark,
                )
                .order_by(Ball.seq.asc())
            )
            replay_rows = (await db.execute(replay_stmt)).all()

        for ball, comm in replay_rows:
            evt = ball_to_response(ball, comm).model_dump(mode="json")
            await websocket.send_json(evt)
            conn.last_sent_seq = ball.seq

        await ws_manager.flush_buffer_and_go_live(conn, high_water_mark)
        await ws_manager.start_sender(conn)

        while not conn.closed:
            # Wait for client disconnect or ping/pong frames
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.debug("WebSocket session ended", extra={"match_id": matchId}, exc_info=True)
    finally:
        ws_manager.unregister(conn)
