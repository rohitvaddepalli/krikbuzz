from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Ensure test environment before importing app
os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-krikbuzz-live-unit-tests-32chars"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["REDIS_URL"] = "redis://127.0.0.1:1/0"  # intentionally unreachable in unit tests
os.environ["AI_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""

from app.core.config import get_settings  # noqa: E402
from app.db import session as db_session  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.seed import seed_demo_match  # noqa: E402
from app.events import bus as event_bus  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.chat.rate_limit import reset_memory_rate_limits  # noqa: E402


@pytest_asyncio.fixture()
async def test_session_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    get_settings.cache_clear()
    event_bus._redis_failed = True
    reset_memory_rate_limits()

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    old_engine = db_session._engine
    old_factory = db_session._session_factory
    db_session._engine = engine
    db_session._session_factory = factory

    async with factory() as db:
        await seed_demo_match(db, match_id="demo")

    try:
        yield factory
    finally:
        db_session._engine = old_engine
        db_session._session_factory = old_factory
        await engine.dispose()


@pytest_asyncio.fixture()
async def client(
    test_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncClient, None]:
    app = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with test_session_factory() as db:
            yield db

    app.dependency_overrides[db_session.get_db] = _override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
