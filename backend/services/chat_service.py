"""RAG chat service: retrieval + grounded answering + persistence."""
from __future__ import annotations

from sqlalchemy.orm import Session

from backend.ai.ai_service import answer_from_context
from backend.config import settings
from backend.models.chat import ChatMessage, ChatSession
from backend.rag.retriever import build_context_block, retrieve_context
from backend.services.activity_service import log_activity
from backend.services.document_service import get_document_ids_for_user
from backend.utils.errors import NotFoundError, ValidationError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)


def _session_title(question: str) -> str:
    cleaned = " ".join(question.split())
    return cleaned[:60] + ("..." if len(cleaned) > 60 else "")


def get_session(db: Session, session_id: int, user_id: int) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None or session.user_id != user_id:
        raise NotFoundError(f"Chat session {session_id} was not found.")
    return session


def list_sessions(db: Session, user_id: int) -> list[ChatSession]:
    return (
        db.query(ChatSession)
        .filter(ChatSession.user_id == user_id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )


def delete_session(db: Session, session_id: int, user_id: int) -> None:
    session = get_session(db, session_id, user_id)
    db.delete(session)
    db.commit()


def ask(
    db: Session,
    user_id: int,
    question: str,
    document_ids: list[int],
    *,
    session_id: int | None = None,
    top_k: int | None = None,
) -> dict:
    """Answer a question, using the selected documents when relevant.

    When documents are selected and contain the answer, the reply is grounded
    and page-cited. Otherwise the assistant answers from general knowledge
    (like ChatGPT) so it never refuses a question.
    """
    question = (question or "").strip()
    if not question:
        raise ValidationError("The question must not be empty.")

    valid_ids = get_document_ids_for_user(db, user_id, document_ids)

    # Resolve / create the session.
    if session_id is not None:
        session = get_session(db, session_id, user_id)
        session.document_ids = valid_ids
    else:
        session = ChatSession(
            user_id=user_id,
            title=_session_title(question),
            document_ids=valid_ids,
        )
        db.add(session)
        db.commit()
        db.refresh(session)

    # Persist the user turn first.
    user_message = ChatMessage(session_id=session.id, role="user", content=question, citations=[])
    db.add(user_message)
    db.commit()

    # Retrieve relevant context, strictly isolated to the selected documents.
    # With no documents selected we skip retrieval entirely and answer from
    # general knowledge (an empty id list must never query the whole store).
    chunks = (
        retrieve_context(db, question, valid_ids, top_k=top_k or settings.retrieval_top_k)
        if valid_ids
        else []
    )

    history = [
        {"role": m.role, "content": m.content}
        for m in session.messages
        if m.id != user_message.id
    ]

    context = build_context_block(chunks)
    answer, found = answer_from_context(context, question, history)

    citations = [c.as_citation() for c in chunks[:5]] if found else []

    assistant_message = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=answer,
        citations=citations,
        used_context=found,
    )
    db.add(assistant_message)
    db.commit()
    db.refresh(assistant_message)

    session.document_ids = valid_ids
    db.commit()

    log_activity(
        db, user_id, "chat",
        f"Asked: {_session_title(question)}",
        document_id=valid_ids[0] if valid_ids else None,
        meta={"found": found, "sources": len(chunks)},
    )

    return {
        "session_id": session.id,
        "answer": answer,
        "citations": citations,
        "found_in_document": found,
        "message": assistant_message,
    }
