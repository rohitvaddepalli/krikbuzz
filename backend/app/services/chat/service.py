from __future__ import annotations

import logging
import uuid

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError, ValidationDomainError
from app.db.base import utc_now
from app.models.entities import ChatMessage, Match, OutboxEvent, User
from app.schemas.chat import ChatHistoryResponse, ChatMessageItem, ChatMessageResponse, ChatUserRef
from app.services.ai.provider import AIProvider, deterministic_moderate, get_ai_provider
from app.services.chat.rate_limit import check_rate_limit
from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def _moderate_message(text: str, provider: AIProvider) -> tuple[bool, str | None]:
    det = deterministic_moderate(text)
    if not det.allowed:
        return False, det.reason

    settings = get_settings()
    if provider.name == "fallback":
        return True, None

    try:
        decision = await provider.moderate_text(
            text=text, timeout_seconds=settings.ai_timeout_seconds
        )
        return decision.allowed, decision.reason
    except Exception as exc:
        logger.warning(
            "AI moderation provider error",
            extra={"provider": provider.name, "error": str(exc)},
        )
        if settings.ai_moderation_fail_closed:
            raise AppError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Chat moderation service is temporarily unavailable. Please try again.",
                code="MODERATION_UNAVAILABLE",
            ) from exc
        return True, None


async def post_chat_message(
    db: AsyncSession,
    match_id: str,
    user: User,
    text: str,
    provider: AIProvider | None = None,
) -> ChatMessageResponse:
    match_exists = (
        await db.execute(select(Match.id).where(Match.id == match_id))
    ).scalar_one_or_none()
    if match_exists is None:
        raise NotFoundError(f"Match '{match_id}' not found", code="MATCH_NOT_FOUND")

    settings = get_settings()
    # Apply rate limit BEFORE moderation to protect AI quota and prevent spam bursts
    await check_rate_limit(
        scope=f"chat:{match_id}",
        subject_id=str(user.id),
        max_requests=settings.chat_rate_limit_max,
        window_seconds=settings.chat_rate_limit_window_seconds,
    )

    ai_provider = provider or get_ai_provider()
    allowed, reason = await _moderate_message(text, ai_provider)
    if not allowed:
        raise ValidationDomainError(
            detail=reason or "Message rejected by chat moderation policy.",
            code="MODERATION_REJECTED",
        )

    now = utc_now()
    msg = ChatMessage(
        match_id=match_id,
        user_id=user.id,
        body=text,
        moderation_status="approved",
        moderation_reason=None,
        created_at=now,
    )
    db.add(msg)
    await db.flush()

    item = ChatMessageItem(
        id=str(msg.id),
        match_id=match_id,
        user=ChatUserRef(id=str(user.id), name=user.name),
        text=msg.body,
        created_at=msg.created_at,
    )
    event_payload = {
        "event_id": str(uuid.uuid4()),
        "type": "chat_message",
        "match_id": match_id,
        "message": item.model_dump(mode="json"),
    }
    db.add(
        OutboxEvent(
            match_id=match_id,
            event_seq=None,
            event_type="chat_message",
            payload=event_payload,
            created_at=now,
        )
    )
    await db.commit()
    return ChatMessageResponse(message=item)


async def get_recent_chat(
    db: AsyncSession, match_id: str, limit: int = 50
) -> ChatHistoryResponse:
    match_exists = (
        await db.execute(select(Match.id).where(Match.id == match_id))
    ).scalar_one_or_none()
    if match_exists is None:
        raise NotFoundError(f"Match '{match_id}' not found", code="MATCH_NOT_FOUND")

    stmt = (
        select(ChatMessage, User.name)
        .join(User, User.id == ChatMessage.user_id)
        .where(
            ChatMessage.match_id == match_id,
            ChatMessage.moderation_status == "approved",
        )
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    items = [
        ChatMessageItem(
            id=str(msg.id),
            match_id=msg.match_id,
            user=ChatUserRef(id=str(msg.user_id), name=user_name),
            text=msg.body,
            created_at=msg.created_at,
        )
        for msg, user_name in reversed(rows)
    ]
    return ChatHistoryResponse(messages=items)
