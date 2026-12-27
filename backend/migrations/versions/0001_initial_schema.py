"""Initial schema for Krikbuzz Live.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-26 17:05:00.000000
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False, server_default="fan"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('fan', 'admin')", name="ck_users_role"),
        sa.CheckConstraint("length(name) BETWEEN 1 AND 80", name="ck_users_name_len"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "matches",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False, server_default="T20 Demo Match"),
        sa.Column("team_a", sa.String(length=80), nullable=False),
        sa.Column("team_b", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="live"),
        sa.Column("current_innings", sa.SmallInteger(), nullable=False, server_default="1"),
        sa.Column("overs_per_innings", sa.SmallInteger(), nullable=False, server_default="20"),
        sa.Column("last_seq", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("target", sa.Integer(), nullable=True),
        sa.Column("current_batter_a", sa.String(length=80), nullable=True),
        sa.Column("current_batter_b", sa.String(length=80), nullable=True),
        sa.Column("striker_index", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("current_bowler", sa.String(length=80), nullable=True),
        sa.Column("result_summary", sa.String(length=200), nullable=True),
        sa.Column("cycle_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("simulated", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('scheduled', 'live', 'completed', 'paused')", name="ck_matches_status"),
        sa.CheckConstraint("current_innings >= 1", name="ck_matches_current_innings"),
        sa.CheckConstraint("last_seq >= 0", name="ck_matches_last_seq"),
        sa.CheckConstraint("team_a <> team_b", name="ck_matches_distinct_teams"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "innings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("innings_number", sa.SmallInteger(), nullable=False),
        sa.Column("batting_team", sa.String(length=80), nullable=False),
        sa.Column("bowling_team", sa.String(length=80), nullable=False),
        sa.Column("total_runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wickets", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("legal_balls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extras_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="not_started"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("innings_number IN (1, 2)", name="ck_innings_number"),
        sa.CheckConstraint("total_runs >= 0", name="ck_innings_total_runs"),
        sa.CheckConstraint("wickets BETWEEN 0 AND 10", name="ck_innings_wickets"),
        sa.CheckConstraint("legal_balls >= 0", name="ck_innings_legal_balls"),
        sa.CheckConstraint("status IN ('not_started', 'live', 'completed')", name="ck_innings_status"),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("match_id", "innings_number", name="uq_innings_match_number"),
    )
    op.create_index(op.f("ix_innings_match_id"), "innings", ["match_id"], unique=False)

    op.create_table(
        "balls",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("innings_id", sa.Uuid(), nullable=False),
        sa.Column("innings_number", sa.SmallInteger(), nullable=False, server_default="1"),
        sa.Column("seq", sa.BigInteger(), nullable=False),
        sa.Column("over_number", sa.SmallInteger(), nullable=False),
        sa.Column("delivery_number", sa.SmallInteger(), nullable=False),
        sa.Column("batter_name", sa.String(length=80), nullable=False),
        sa.Column("bowler_name", sa.String(length=80), nullable=False),
        sa.Column("runs_batter", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("extras", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("extra_type", sa.String(length=16), nullable=True),
        sa.Column("total_runs", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("is_legal", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("wicket", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("dismissal_type", sa.String(length=24), nullable=True),
        sa.Column("fielder_name", sa.String(length=80), nullable=True),
        sa.Column("score_runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("score_wickets", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("score_legal_balls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("seq > 0", name="ck_balls_seq_pos"),
        sa.CheckConstraint("over_number > 0", name="ck_balls_over_pos"),
        sa.CheckConstraint("delivery_number > 0", name="ck_balls_delivery_pos"),
        sa.CheckConstraint("runs_batter >= 0", name="ck_balls_runs_batter_nn"),
        sa.CheckConstraint("extras >= 0", name="ck_balls_extras_nn"),
        sa.CheckConstraint("total_runs = runs_batter + extras", name="ck_balls_total_runs"),
        sa.CheckConstraint(
            "extra_type IS NULL OR extra_type IN ('wide', 'no_ball', 'bye', 'leg_bye', 'penalty')",
            name="ck_balls_extra_type",
        ),
        sa.CheckConstraint("wicket = false OR dismissal_type IS NOT NULL", name="ck_balls_wicket_type"),
        sa.ForeignKeyConstraint(["innings_id"], ["innings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("match_id", "seq", name="uq_balls_match_seq"),
    )
    op.create_index("ix_balls_match_seq", "balls", ["match_id", "seq"], unique=False)
    op.create_index(
        "ix_balls_match_innings_over",
        "balls",
        ["match_id", "innings_id", "over_number", "delivery_number"],
        unique=False,
    )
    op.create_index("ix_balls_innings_batter", "balls", ["innings_id", "batter_name"], unique=False)

    op.create_table(
        "over_settlements",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("innings_number", sa.SmallInteger(), nullable=False),
        sa.Column("over_number", sa.SmallInteger(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column("actual_runs", sa.Integer(), nullable=True),
        sa.Column("actual_bucket", sa.String(length=8), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("settled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("over_number > 0", name="ck_over_settlements_over_pos"),
        sa.CheckConstraint("innings_number IN (1, 2)", name="ck_over_settlements_innings"),
        sa.CheckConstraint("status IN ('open', 'locked', 'settled')", name="ck_over_settlements_status"),
        sa.CheckConstraint(
            "actual_bucket IS NULL OR actual_bucket IN ('0-5', '6-10', '11+')",
            name="ck_over_settlements_bucket",
        ),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("match_id", "innings_number", "over_number", name="uq_over_settlements_target"),
    )
    op.create_index(op.f("ix_over_settlements_match_id"), "over_settlements", ["match_id"], unique=False)

    op.create_table(
        "predictions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("innings_number", sa.SmallInteger(), nullable=False),
        sa.Column("over_number", sa.SmallInteger(), nullable=False),
        sa.Column("bucket", sa.String(length=8), nullable=False),
        sa.Column("points", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("settled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("bucket IN ('0-5', '6-10', '11+')", name="ck_predictions_bucket"),
        sa.CheckConstraint("points IN (0, 3, 10)", name="ck_predictions_points"),
        sa.CheckConstraint("over_number > 0", name="ck_predictions_over_pos"),
        sa.CheckConstraint("innings_number IN (1, 2)", name="ck_predictions_innings"),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "match_id", "innings_number", "over_number", name="uq_predictions_user_target"
        ),
    )
    op.create_index("ix_predictions_match_user", "predictions", ["match_id", "user_id"], unique=False)
    op.create_index(
        "ix_predictions_match_innings_over",
        "predictions",
        ["match_id", "innings_number", "over_number"],
        unique=False,
    )

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("body", sa.String(length=500), nullable=False),
        sa.Column("moderation_status", sa.String(length=16), nullable=False, server_default="approved"),
        sa.Column("moderation_reason", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "moderation_status IN ('approved', 'rejected', 'review')",
            name="ck_chat_moderation_status",
        ),
        sa.CheckConstraint("length(body) BETWEEN 1 AND 500", name="ck_chat_body_len"),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_chat_match_created", "chat_messages", ["match_id", "created_at"], unique=False)
    op.create_index("ix_chat_user_created", "chat_messages", ["user_id", "created_at"], unique=False)

    op.create_table(
        "outbox_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("event_seq", sa.BigInteger(), nullable=True),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("payload", json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_outbox_match_seq", "outbox_events", ["match_id", "event_seq"], unique=False)
    op.create_index(
        "ix_outbox_published_created", "outbox_events", ["published_at", "created_at"], unique=False
    )

    op.create_table(
        "ball_commentaries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ball_id", sa.Uuid(), nullable=False),
        sa.Column("content", sa.String(length=240), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("model", sa.String(length=80), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="fallback"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('generated', 'fallback', 'failed')", name="ck_commentary_status"),
        sa.ForeignKeyConstraint(["ball_id"], ["balls.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ball_id"),
    )

    op.create_table(
        "simulator_leases",
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("owner_id", sa.String(length=80), nullable=False),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_paused", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("match_id"),
    )


def downgrade() -> None:
    op.drop_table("simulator_leases")
    op.drop_table("ball_commentaries")
    op.drop_index("ix_outbox_published_created", table_name="outbox_events")
    op.drop_index("ix_outbox_match_seq", table_name="outbox_events")
    op.drop_table("outbox_events")
    op.drop_index("ix_chat_user_created", table_name="chat_messages")
    op.drop_index("ix_chat_match_created", table_name="chat_messages")
    op.drop_table("chat_messages")
    op.drop_index("ix_predictions_match_innings_over", table_name="predictions")
    op.drop_index("ix_predictions_match_user", table_name="predictions")
    op.drop_table("predictions")
    op.drop_index(op.f("ix_over_settlements_match_id"), table_name="over_settlements")
    op.drop_table("over_settlements")
    op.drop_index("ix_balls_innings_batter", table_name="balls")
    op.drop_index("ix_balls_match_innings_over", table_name="balls")
    op.drop_index("ix_balls_match_seq", table_name="balls")
    op.drop_table("balls")
    op.drop_index(op.f("ix_innings_match_id"), table_name="innings")
    op.drop_table("innings")
    op.drop_table("matches")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
