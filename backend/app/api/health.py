from __future__ import annotations

from app.db.session import get_session_factory
from app.events.bus import get_redis_client
from fastapi import APIRouter
from sqlalchemy import text

router = APIRouter(tags=["health"])


@router.get("/api/health")
async def health() -> dict[str, str]:
    """Lightweight process health check matching the exact contract."""
    return {"status": "ok"}


@router.get("/api/ready")
async def ready() -> dict[str, object]:
    db_ok = False
    redis_ok = False
    try:
        factory = get_session_factory()
        async with factory() as db:
            await db.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False

    client = await get_redis_client()
    redis_ok = client is not None
    return {"status": "ready" if db_ok else "degraded", "database": db_ok, "redis": redis_ok}
