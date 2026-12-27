from __future__ import annotations

import asyncio
import json
import logging
import uuid

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.base import utc_now
from app.db.session import dispose_engine, get_session_factory
from app.domain.cricket import build_fallback_commentary
from app.models.entities import Ball, BallCommentary, OutboxEvent
from app.services.ai.provider import AIProvider, get_ai_provider
from sqlalchemy import select

logger = logging.getLogger(__name__)

COMMENTARY_SYSTEM_PROMPT = (
    "You are a concise cricket commentator. "
    "Write exactly one short sentence using only the supplied structured delivery facts. "
    "Do not invent player names, scores, boundaries, wickets, intent, or career stats. "
    "Return plain text only, maximum 180 characters."
)


async def generate_commentary_for_ball(
    ball: Ball, provider: AIProvider, timeout_seconds: float
) -> tuple[str, str, str | None, str]:
    """Return (content, provider_name, model_name, status)."""
    fallback = build_fallback_commentary(
        batter_name=ball.batter_name,
        bowler_name=ball.bowler_name,
        runs_batter=ball.runs_batter,
        extras=ball.extras,
        extra_type=ball.extra_type,
        total_runs=ball.total_runs,
        wicket=ball.wicket,
        dismissal_type=ball.dismissal_type,
    )
    if provider.name == "fallback":
        return fallback[:240], "fallback", None, "fallback"

    facts = {
        "batter": ball.batter_name,
        "bowler": ball.bowler_name,
        "runs_batter": ball.runs_batter,
        "extras": ball.extras,
        "total_runs": ball.total_runs,
        "extra_type": ball.extra_type,
        "is_legal": ball.is_legal,
        "wicket": ball.wicket,
        "dismissal_type": ball.dismissal_type,
    }
    try:
        text = await provider.generate_text(
            system_prompt=COMMENTARY_SYSTEM_PROMPT,
            user_prompt=json.dumps(facts),
            timeout_seconds=timeout_seconds,
        )
        cleaned = " ".join(text.strip().splitlines())
        if not cleaned or len(cleaned) > 180:
            return fallback[:240], "fallback", None, "fallback"
        model_name = getattr(provider, "model", None)
        return cleaned, provider.name, model_name, "generated"
    except Exception as exc:
        logger.warning(
            "Commentary generation failed; using fallback",
            extra={"ball_seq": ball.seq, "error": str(exc)},
        )
        return fallback[:240], "fallback", None, "fallback"


async def process_pending_commentaries(batch_size: int = 10) -> int:
    settings = get_settings()
    provider = get_ai_provider()
    factory = get_session_factory()
    processed = 0

    async with factory() as db:
        stmt = (
            select(Ball)
            .outerjoin(BallCommentary, BallCommentary.ball_id == Ball.id)
            .where(BallCommentary.id.is_(None))
            .order_by(Ball.seq.desc())
            .limit(batch_size)
        )
        balls = (await db.execute(stmt)).scalars().all()
        if not balls:
            return 0

        for ball in balls:
            content, prov, model, status_val = await generate_commentary_for_ball(
                ball, provider, settings.ai_timeout_seconds
            )
            now = utc_now()
            db.add(
                BallCommentary(
                    ball_id=ball.id,
                    content=content,
                    provider=prov,
                    model=model,
                    status=status_val,
                    created_at=now,
                )
            )
            db.add(
                OutboxEvent(
                    id=uuid.uuid4(),
                    match_id=ball.match_id,
                    event_seq=ball.seq,
                    event_type="commentary",
                    payload={
                        "type": "commentary",
                        "match_id": ball.match_id,
                        "seq": ball.seq,
                        "text": content,
                        "source": status_val,
                    },
                    created_at=now,
                )
            )
            processed += 1

        await db.commit()

    return processed


async def run_ai_worker_loop() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("Starting AI commentary worker", extra={"provider": settings.ai_provider})

    try:
        while True:
            try:
                count = await process_pending_commentaries(batch_size=10)
                if count > 0:
                    continue
            except Exception:
                logger.exception("AI worker tick failed")
            await asyncio.sleep(0.5)
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(run_ai_worker_loop())
