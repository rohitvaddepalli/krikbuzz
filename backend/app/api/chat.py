from __future__ import annotations

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.entities import User
from app.schemas.chat import (
    AskRequest,
    AskResponse,
    ChatHistoryResponse,
    ChatMessageResponse,
    ChatPostRequest,
)
from app.services.ask.service import answer_match_question
from app.services.chat.rate_limit import check_rate_limit
from app.services.chat.service import get_recent_chat, post_chat_message
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/api/matches", tags=["chat-and-ai"])


@router.get("/{match_id}/chat", response_model=ChatHistoryResponse)
async def read_chat_history(
    match_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> ChatHistoryResponse:
    return await get_recent_chat(db, match_id=match_id, limit=limit)


@router.post(
    "/{match_id}/chat",
    response_model=ChatMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_chat_message(
    match_id: str,
    payload: ChatPostRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatMessageResponse:
    return await post_chat_message(db, match_id=match_id, user=current_user, text=payload.text)


@router.post("/{match_id}/ask", response_model=AskResponse)
async def ask_the_match(
    match_id: str,
    payload: AskRequest,
    db: AsyncSession = Depends(get_db),
) -> AskResponse:
    settings = get_settings()
    await check_rate_limit(
        scope=f"ask:{match_id}",
        subject_id="global-ask",
        max_requests=settings.ask_rate_limit_max,
        window_seconds=settings.ask_rate_limit_window_seconds,
    )
    answer = await answer_match_question(db, match_id=match_id, question=payload.question)
    return AskResponse(answer=answer)
