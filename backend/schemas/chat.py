"""Schemas for the RAG chat feature."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class Citation(BaseModel):
    document_id: int
    document_name: str
    page: int
    snippet: str
    score: float = 0.0


class ChatAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    document_ids: list[int] = Field(default_factory=list)
    session_id: int | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    citations: list[dict] = Field(default_factory=list)
    used_context: bool = True
    created_at: datetime


class ChatResponse(BaseModel):
    session_id: int
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    found_in_document: bool = True
    message: ChatMessageOut


class ChatSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    document_ids: list[int] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ChatSessionDetailOut(ChatSessionOut):
    messages: list[ChatMessageOut] = Field(default_factory=list)
