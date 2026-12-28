"""AI notes generation service."""
from __future__ import annotations

from sqlalchemy.orm import Session

from backend.ai.ai_service import generate_notes
from backend.models.note import Note
from backend.rag.retriever import build_context_block, get_document_digest, retrieve_context
from backend.schemas.study import NOTE_TYPES
from backend.services.activity_service import log_activity
from backend.services.document_service import get_document_ids_for_user
from backend.utils.errors import NotFoundError, ValidationError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)


def generate(db: Session, user_id: int, document_ids: list[int], note_type: str, style: str, topic: str | None) -> Note:
    if note_type not in NOTE_TYPES:
        raise ValidationError(f"Unknown note type '{note_type}'. Allowed: {', '.join(NOTE_TYPES)}")
    clean_topic = (topic or "").strip() or None
    valid_ids = get_document_ids_for_user(db, user_id, document_ids) if document_ids else []
    if not valid_ids and not clean_topic:
        raise ValidationError("Please select at least one document or enter a topic.")

    if valid_ids:
        if clean_topic:
            chunks = retrieve_context(db, clean_topic, valid_ids, top_k=12)
            digest = build_context_block(chunks, max_chars=14000) if chunks else get_document_digest(db, valid_ids, strategy="spread")
        else:
            digest = get_document_digest(db, valid_ids, strategy="spread")
    else:
        digest = ""

    result = generate_notes(digest, note_type, style, clean_topic)

    note = Note(
        user_id=user_id,
        document_id=valid_ids[0] if valid_ids else None,
        note_type=note_type,
        style=style,
        topic=clean_topic,
        title=result["title"][:500],
        content=result["content"],
        sections=result["sections"],
        page_references=result["page_references"],
    )
    db.add(note)
    db.commit()
    db.refresh(note)

    log_activity(
        db, user_id, "note_generated",
        f"Generated {note_type.replace('_', ' ')} notes: {note.title}",
        document_id=valid_ids[0] if valid_ids else None,
        meta={"sections": len(result["sections"]), "general_ai": not valid_ids},
    )
    return note


def list_notes(db: Session, user_id: int, document_id: int | None = None) -> list[Note]:
    query = db.query(Note).filter(Note.user_id == user_id)
    if document_id is not None:
        query = query.filter(Note.document_id == document_id)
    return query.order_by(Note.created_at.desc()).all()


def get_note(db: Session, note_id: int, user_id: int) -> Note:
    note = db.get(Note, note_id)
    if note is None or note.user_id != user_id:
        raise NotFoundError(f"Note {note_id} was not found.")
    return note


def delete_note(db: Session, note_id: int, user_id: int) -> None:
    note = get_note(db, note_id, user_id)
    db.delete(note)
    db.commit()
