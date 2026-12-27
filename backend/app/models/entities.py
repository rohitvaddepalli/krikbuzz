from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

JSONType = JSON().with_variant(JSONB(), "postgresql")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('fan', 'admin')", name="ck_users_role"),
        CheckConstraint("length(name) BETWEEN 1 AND 80", name="ck_users_name_len"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="fan")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        CheckConstraint(
            "status IN ('scheduled', 'live', 'completed', 'paused')",
            name="ck_matches_status",
        ),
        CheckConstraint("current_innings >= 1", name="ck_matches_current_innings"),
        CheckConstraint("last_seq >= 0", name="ck_matches_last_seq"),
        CheckConstraint("team_a <> team_b", name="ck_matches_distinct_teams"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False, default="T20 Demo Match")
    team_a: Mapped[str] = mapped_column(String(80), nullable=False)
    team_b: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="live")
    current_innings: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    overs_per_innings: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=20)
    last_seq: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    target: Mapped[int | None] = mapped_column(Integer, nullable=True)
    current_batter_a: Mapped[str | None] = mapped_column(String(80), nullable=True)
    current_batter_b: Mapped[str | None] = mapped_column(String(80), nullable=True)
    striker_index: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    current_bowler: Mapped[str | None] = mapped_column(String(80), nullable=True)
    result_summary: Mapped[str | None] = mapped_column(String(200), nullable=True)
    cycle_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    innings_list: Mapped[list[Innings]] = relationship(
        "Innings", back_populates="match", cascade="all, delete-orphan"
    )


class Innings(Base):
    __tablename__ = "innings"
    __table_args__ = (
        UniqueConstraint("match_id", "innings_number", name="uq_innings_match_number"),
        CheckConstraint("innings_number IN (1, 2)", name="ck_innings_number"),
        CheckConstraint("total_runs >= 0", name="ck_innings_total_runs"),
        CheckConstraint("wickets BETWEEN 0 AND 10", name="ck_innings_wickets"),
        CheckConstraint("legal_balls >= 0", name="ck_innings_legal_balls"),
        CheckConstraint(
            "status IN ('not_started', 'live', 'completed')",
            name="ck_innings_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    innings_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    batting_team: Mapped[str] = mapped_column(String(80), nullable=False)
    bowling_team: Mapped[str] = mapped_column(String(80), nullable=False)
    total_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    wickets: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    legal_balls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extras_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="not_started")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    match: Mapped[Match] = relationship("Match", back_populates="innings_list")


class Ball(Base):
    __tablename__ = "balls"
    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_balls_match_seq"),
        CheckConstraint("seq > 0", name="ck_balls_seq_pos"),
        CheckConstraint("over_number > 0", name="ck_balls_over_pos"),
        CheckConstraint("delivery_number > 0", name="ck_balls_delivery_pos"),
        CheckConstraint("runs_batter >= 0", name="ck_balls_runs_batter_nn"),
        CheckConstraint("extras >= 0", name="ck_balls_extras_nn"),
        CheckConstraint("total_runs = runs_batter + extras", name="ck_balls_total_runs"),
        CheckConstraint(
            "extra_type IS NULL OR extra_type IN ('wide', 'no_ball', 'bye', 'leg_bye', 'penalty')",
            name="ck_balls_extra_type",
        ),
        CheckConstraint("wicket = false OR dismissal_type IS NOT NULL", name="ck_balls_wicket_type"),
        Index("ix_balls_match_seq", "match_id", "seq"),
        Index("ix_balls_match_innings_over", "match_id", "innings_id", "over_number", "delivery_number"),
        Index("ix_balls_innings_batter", "innings_id", "batter_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    innings_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("innings.id", ondelete="CASCADE"), nullable=False
    )
    innings_number: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    seq: Mapped[int] = mapped_column(BigInteger, nullable=False)
    over_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    delivery_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    batter_name: Mapped[str] = mapped_column(String(80), nullable=False)
    bowler_name: Mapped[str] = mapped_column(String(80), nullable=False)
    runs_batter: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    extras: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    extra_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    total_runs: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    is_legal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    wicket: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    dismissal_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    fielder_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    score_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    score_wickets: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    score_legal_balls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    commentary_record: Mapped[BallCommentary | None] = relationship(
        "BallCommentary", back_populates="ball", uselist=False, cascade="all, delete-orphan"
    )


class OverSettlement(Base):
    __tablename__ = "over_settlements"
    __table_args__ = (
        UniqueConstraint(
            "match_id",
            "innings_number",
            "over_number",
            name="uq_over_settlements_target",
        ),
        CheckConstraint("over_number > 0", name="ck_over_settlements_over_pos"),
        CheckConstraint("innings_number IN (1, 2)", name="ck_over_settlements_innings"),
        CheckConstraint(
            "status IN ('open', 'locked', 'settled')",
            name="ck_over_settlements_status",
        ),
        CheckConstraint(
            "actual_bucket IS NULL OR actual_bucket IN ('0-5', '6-10', '11+')",
            name="ck_over_settlements_bucket",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    innings_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    over_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    actual_runs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actual_bucket: Mapped[str | None] = mapped_column(String(8), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "match_id",
            "innings_number",
            "over_number",
            name="uq_predictions_user_target",
        ),
        CheckConstraint("bucket IN ('0-5', '6-10', '11+')", name="ck_predictions_bucket"),
        CheckConstraint("points IN (0, 3, 10)", name="ck_predictions_points"),
        CheckConstraint("over_number > 0", name="ck_predictions_over_pos"),
        CheckConstraint("innings_number IN (1, 2)", name="ck_predictions_innings"),
        Index("ix_predictions_match_user", "match_id", "user_id"),
        Index("ix_predictions_match_innings_over", "match_id", "innings_number", "over_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    innings_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    over_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    bucket: Mapped[str] = mapped_column(String(8), nullable=False)
    points: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint(
            "moderation_status IN ('approved', 'rejected', 'review')",
            name="ck_chat_moderation_status",
        ),
        CheckConstraint("length(body) BETWEEN 1 AND 500", name="ck_chat_body_len"),
        Index("ix_chat_match_created", "match_id", "created_at"),
        Index("ix_chat_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    body: Mapped[str] = mapped_column(String(500), nullable=False)
    moderation_status: Mapped[str] = mapped_column(String(16), nullable=False, default="approved")
    moderation_reason: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    user: Mapped[User] = relationship("User")


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (
        Index("ix_outbox_match_seq", "match_id", "event_seq"),
        Index("ix_outbox_published_created", "published_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    match_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_seq: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class BallCommentary(Base):
    __tablename__ = "ball_commentaries"
    __table_args__ = (
        CheckConstraint(
            "status IN ('generated', 'fallback', 'failed')",
            name="ck_commentary_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ball_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("balls.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    content: Mapped[str] = mapped_column(String(240), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="fallback")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    ball: Mapped[Ball] = relationship("Ball", back_populates="commentary_record")


class SimulatorLease(Base):
    __tablename__ = "simulator_leases"

    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), primary_key=True
    )
    owner_id: Mapped[str] = mapped_column(String(80), nullable=False)
    lease_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    heartbeat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    is_paused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
