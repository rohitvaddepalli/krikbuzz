from __future__ import annotations

import asyncio
import logging
import os
import socket
import uuid

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.seed import seed_demo_match
from app.db.session import dispose_engine, get_session_factory
from app.services.matches.service import acquire_or_renew_lease, commit_next_delivery

logger = logging.getLogger(__name__)


async def run_simulator_loop() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)

    if not settings.simulator_enabled:
        logger.info("Simulator disabled by configuration")
        return

    match_id = settings.simulator_match_id
    interval = max(0.5, settings.simulator_interval_seconds)
    owner_id = f"{socket.gethostname()}-{os.getpid()}-{uuid.uuid4().hex[:6]}"
    factory = get_session_factory()

    logger.info(
        "Starting simulator worker",
        extra={"match_id": match_id, "owner_id": owner_id, "interval_s": interval},
    )

    async with factory() as db:
        await seed_demo_match(db, match_id=match_id)

    try:
        while True:
            try:
                async with factory() as db:
                    has_lease, is_paused = await acquire_or_renew_lease(
                        db,
                        match_id=match_id,
                        owner_id=owner_id,
                        lease_seconds=settings.simulator_lease_seconds,
                    )
                    if has_lease and not is_paused:
                        result = await commit_next_delivery(db, match_id=match_id)
                        if result is not None:
                            ball, _ = result
                            logger.info(
                                "Committed simulated ball",
                                extra={
                                    "match_id": match_id,
                                    "seq": ball.seq,
                                    "innings": ball.innings_number,
                                    "over": ball.over_number,
                                    "total_runs": ball.total_runs,
                                    "wicket": ball.wicket,
                                },
                            )
            except Exception:
                logger.exception("Simulator tick failed", extra={"match_id": match_id})
            await asyncio.sleep(interval)
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(run_simulator_loop())
