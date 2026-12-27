from __future__ import annotations

import asyncio
import logging

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import hash_password
from app.db.base import utc_now
from app.db.session import dispose_engine, get_session_factory
from app.domain.cricket import TEAM_A_BATTERS, TEAM_A_NAME, TEAM_B_BOWLERS, TEAM_B_NAME
from app.models.entities import Innings, Match, OverSettlement, User
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def seed_demo_match(db: AsyncSession, match_id: str | None = None) -> Match:
    settings = get_settings()
    target_id = match_id or settings.simulator_match_id

    result = await db.execute(select(Match).where(Match.id == target_id))
    match = result.scalar_one_or_none()
    if match is None:
        match = Match(
            id=target_id,
            title="Krikbuzz Live Demo T20",
            team_a=TEAM_A_NAME,
            team_b=TEAM_B_NAME,
            status="live",
            current_innings=1,
            overs_per_innings=settings.simulator_overs_per_innings,
            last_seq=0,
            target=None,
            current_batter_a=TEAM_A_BATTERS[0],
            current_batter_b=TEAM_A_BATTERS[1],
            striker_index=0,
            current_bowler=TEAM_B_BOWLERS[0],
            result_summary=None,
            cycle_number=1,
            simulated=True,
        )
        db.add(match)
        await db.flush()

    innings_result = await db.execute(
        select(Innings).where(Innings.match_id == target_id, Innings.innings_number == 1)
    )
    if innings_result.scalar_one_or_none() is None:
        innings_1 = Innings(
            match_id=target_id,
            innings_number=1,
            batting_team=match.team_a,
            bowling_team=match.team_b,
            total_runs=0,
            wickets=0,
            legal_balls=0,
            extras_total=0,
            status="live",
            started_at=utc_now(),
        )
        db.add(innings_1)

    settlement_result = await db.execute(
        select(OverSettlement).where(
            OverSettlement.match_id == target_id,
            OverSettlement.innings_number == 1,
            OverSettlement.over_number == 1,
        )
    )
    if settlement_result.scalar_one_or_none() is None:
        db.add(
            OverSettlement(
                match_id=target_id,
                innings_number=1,
                over_number=1,
                status="open",
            )
        )

    await db.commit()
    await db.refresh(match)
    return match


async def bootstrap_admin_user(db: AsyncSession) -> None:
    settings = get_settings()
    email = settings.bootstrap_admin_email.strip().lower()
    password = settings.bootstrap_admin_password
    if not email or not password:
        return

    result = await db.execute(select(User).where(User.email == email))
    if result.scalar_one_or_none() is not None:
        return

    admin = User(
        email=email,
        name=settings.bootstrap_admin_name.strip() or "Match Admin",
        password_hash=hash_password(password),
        role="admin",
        is_active=True,
    )
    db.add(admin)
    await db.commit()
    logger.info("Bootstrapped admin user", extra={"email": email})


async def run_seed() -> None:
    configure_logging(get_settings().log_level)
    factory = get_session_factory()
    async with factory() as db:
        match = await seed_demo_match(db)
        await bootstrap_admin_user(db)
        logger.info("Seed completed", extra={"match_id": match.id})
    await dispose_engine()


if __name__ == "__main__":
    asyncio.run(run_seed())
