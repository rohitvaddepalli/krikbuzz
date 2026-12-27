from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChatPostRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    text: str = Field(min_length=1, max_length=500)

    @field_validator("text")
    @classmethod
    def strip_text(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty")
        return cleaned


class ChatUserRef(BaseModel):
    id: str
    name: str


class ChatMessageItem(BaseModel):
    id: str
    match_id: str
    user: ChatUserRef
    text: str
    created_at: datetime


class ChatMessageResponse(BaseModel):
    message: ChatMessageItem


class ChatHistoryResponse(BaseModel):
    messages: list[ChatMessageItem]


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    question: str = Field(min_length=1, max_length=400)

    @field_validator("question")
    @classmethod
    def strip_question(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty")
        return cleaned


class AskResponse(BaseModel):
    answer: str
