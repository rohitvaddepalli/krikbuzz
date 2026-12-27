from __future__ import annotations

import asyncio
import logging

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.base import utc_now
from app.db.session import dispose_engine, get_session_factory
from app.events.bus import publish_match_event, reset_redis_client
from app.models.entities import OutboxEvent
from sqlalchemy import select

logger = logging.getLogger(__name__)


async def publish_pending_outbox_events(
    batch_size: int = 50,
    local_broadcast: callable | None = None,
) -> int:
    """Publish unpublished outbox rows in creation/sequence order.

    When running single-process without Redis, `local_broadcast` delivers events
    directly to in-process WebSocket rooms so live updates work without Redis.
    """
    factory = get_session_factory()
    published_count = 0

    async with factory() as db:
        res = await db.execute(
            select(OutboxEvent)
            .where(OutboxEvent.published_at.is_(None))
            .order_by(OutboxEvent.created_at.asc(), OutboxEvent.event_seq.asc().nulls_last())
            .limit(batch_size)
        )
        rows = res.scalars().all()
        if not rows:
            return 0

        for row in rows:
            row.attempts += 1
            ok = await publish_match_event(row.match_id, row.payload)
            if ok:
                row.published_at = utc_now()
                row.last_error = None
                published_count += 1
            elif local_broadcast is not None:
                local_broadcast(row.match_id, row.payload)
                row.published_at = utc_now()
                row.last_error = None
                published_count += 1
            else:
                row.last_error = "Redis publish unavailable"
                # Preserve ordering by stopping on first failure
                break

        await db.commit()

    return published_count


async def run_outbox_loop() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    poll_s = max(0.05, settings.outbox_poll_interval_ms / 1000.0)
    batch = max(1, settings.outbox_batch_size)

    logger.info("Starting outbox publisher", extra={"poll_s": poll_s, "batch_size": batch})

    try:
        while True:
            try:
                count = await publish_pending_outbox_events(batch_size=batch)
                if count > 0:
                    continue
            except Exception:
                logger.exception("Outbox publisher tick failed")
            await asyncio.sleep(poll_s)
    finally:
        await reset_redis_client()
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(run_outbox_loop())
