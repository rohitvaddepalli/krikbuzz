from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import auth, chat, health, matches, predictions, websocket
from app.core.config import get_settings
from app.core.errors import AppError, RateLimitError
from app.core.logging import configure_logging
from app.db.seed import bootstrap_admin_user, seed_demo_match
from app.db.session import dispose_engine, get_session_factory
from app.events.bus import reset_redis_client
from app.websocket.manager import ws_manager
from app.workers.ai_worker import process_pending_commentaries
from app.workers.outbox_publisher import publish_pending_outbox_events
from app.workers.simulator import run_simulator_loop

logger = logging.getLogger(__name__)


async def _embedded_outbox_loop(poll_s: float, batch_size: int) -> None:
    while True:
        try:
            count = await publish_pending_outbox_events(
                batch_size=batch_size,
                local_broadcast=ws_manager.broadcast,
            )
            if count > 0:
                continue
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Embedded outbox tick failed")
        await asyncio.sleep(poll_s)


async def _embedded_ai_loop() -> None:
    while True:
        try:
            count = await process_pending_commentaries(batch_size=10)
            if count > 0:
                continue
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Embedded AI worker tick failed")
        await asyncio.sleep(0.5)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info(
        "Starting Krikbuzz Live API",
        extra={"env": settings.app_env, "embedded_workers": settings.run_embedded_workers},
    )
    background_tasks: list[asyncio.Task[None]] = []
    if settings.app_env != "test":
        await ws_manager.start_redis_listener()
        if settings.run_embedded_workers:
            factory = get_session_factory()
            async with factory() as db:
                await seed_demo_match(db, match_id=settings.simulator_match_id)
                await bootstrap_admin_user(db)
            poll_s = max(0.05, settings.outbox_poll_interval_ms / 1000.0)
            background_tasks.append(asyncio.create_task(run_simulator_loop()))
            background_tasks.append(
                asyncio.create_task(_embedded_outbox_loop(poll_s, max(1, settings.outbox_batch_size)))
            )
            background_tasks.append(asyncio.create_task(_embedded_ai_loop()))
    yield
    for task in background_tasks:
        task.cancel()
    for task in background_tasks:
        try:
            await task
        except asyncio.CancelledError:
            pass
    await ws_manager.stop_redis_listener()
    await reset_redis_client()
    await dispose_engine()
    logger.info("Stopped Krikbuzz Live API")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Krikbuzz Live API",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(RateLimitError)
    async def rate_limit_handler(_request: Request, exc: RateLimitError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": exc.code},
            headers={"Retry-After": str(exc.retry_after)},
        )

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": exc.code},
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(matches.router)
    app.include_router(predictions.router)
    app.include_router(chat.router)
    app.include_router(websocket.router)

    return app


app = create_app()
