from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_secret_key: str = "dev-insecure-app-secret-change-in-production"
    log_level: str = "INFO"

    jwt_secret_key: str = "dev-insecure-jwt-secret-change-in-production-min-32"
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "krikbuzz-live"
    jwt_audience: str = "krikbuzz-live-clients"
    jwt_access_token_minutes: int = 60

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/krikbuzz"
    database_url_sync: str = "postgresql://postgres:postgres@localhost:5432/krikbuzz"
    redis_url: str = "redis://localhost:6379/0"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    bootstrap_admin_email: str = ""
    bootstrap_admin_password: str = ""
    bootstrap_admin_name: str = "Match Admin"

    simulator_enabled: bool = True
    simulator_match_id: str = "demo"
    simulator_interval_seconds: float = 3.0
    simulator_lease_seconds: int = 15
    simulator_overs_per_innings: int = 20

    # When true, simulator, outbox publisher, and AI commentary worker run
    # as asyncio background tasks inside the FastAPI process (single-service deploys).
    run_embedded_workers: bool = False
    auto_migrate: bool = False

    outbox_poll_interval_ms: int = 100
    outbox_batch_size: int = 50

    ai_provider: str = "gemini"
    ai_api_key: str = Field(default="")
    ai_model: str = Field(default="")
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="")
    ai_timeout_seconds: float = 5.0
    ai_max_concurrency: int = 4
    ai_moderation_fail_closed: bool = True

    chat_rate_limit_max: int = 5
    chat_rate_limit_window_seconds: int = 10
    ask_rate_limit_max: int = 15
    ask_rate_limit_window_seconds: int = 60

    ws_client_queue_size: int = 128

    @computed_field  # type: ignore[prop-decorator]
    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def effective_ai_api_key(self) -> str:
        return (self.ai_api_key or self.gemini_api_key).strip()

    @computed_field  # type: ignore[prop-decorator]
    @property
    def effective_ai_model(self) -> str:
        return (self.ai_model or self.gemini_model or "gemini-2.0-flash").strip()


@lru_cache
def get_settings() -> Settings:
    return Settings()
