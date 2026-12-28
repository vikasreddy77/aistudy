"""RAG chat routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.user import User
from backend.schemas.chat import (
    ChatAskRequest,
    ChatResponse,
    ChatSessionDetailOut,
    ChatSessionOut,
    Citation,
)
from backend.schemas.document import MessageResponse
from backend.services import chat_service
from backend.utils.security import get_current_user

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/ask", response_model=ChatResponse)
def ask(
    payload: ChatAskRequest,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> ChatResponse:
    result = chat_service.ask(
        db,
        current.id,
        payload.question,
        payload.document_ids,
        session_id=payload.session_id,
        top_k=payload.top_k,
    )
    return ChatResponse(
        session_id=result["session_id"],
        answer=result["answer"],
        citations=[Citation(**c) for c in result["citations"]],
        found_in_document=result["found_in_document"],
        message=result["message"],
    )


@router.get("/sessions", response_model=list[ChatSessionOut])
def list_sessions(
    db: Session = Depends(get_db), current: User = Depends(get_current_user)
) -> list[ChatSessionOut]:
    return [ChatSessionOut.model_validate(s) for s in chat_service.list_sessions(db, current.id)]


@router.get("/sessions/{session_id}", response_model=ChatSessionDetailOut)
def get_session(
    session_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> ChatSessionDetailOut:
    session = chat_service.get_session(db, session_id, current.id)
    return ChatSessionDetailOut.model_validate(session)


@router.delete("/sessions/{session_id}", response_model=MessageResponse)
def delete_session(
    session_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> MessageResponse:
    chat_service.delete_session(db, session_id, current.id)
    return MessageResponse(message="Chat session deleted.")
