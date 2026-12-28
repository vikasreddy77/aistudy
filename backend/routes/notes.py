"""AI notes routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.user import User
from backend.schemas.document import MessageResponse
from backend.schemas.study import NoteOut, NoteRequest
from backend.services import notes_service
from backend.utils.security import get_current_user

router = APIRouter(prefix="/api/notes", tags=["notes"])


@router.post("", response_model=NoteOut)
def generate_note(
    payload: NoteRequest,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> NoteOut:
    note = notes_service.generate(
        db, current.id, payload.document_ids, payload.note_type, payload.style, payload.topic
    )
    return NoteOut.model_validate(note)


@router.get("", response_model=list[NoteOut])
def list_notes(
    document_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> list[NoteOut]:
    return [NoteOut.model_validate(n) for n in notes_service.list_notes(db, current.id, document_id)]


@router.get("/{note_id}", response_model=NoteOut)
def get_note(
    note_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> NoteOut:
    return NoteOut.model_validate(notes_service.get_note(db, note_id, current.id))


@router.delete("/{note_id}", response_model=MessageResponse)
def delete_note(
    note_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> MessageResponse:
    notes_service.delete_note(db, note_id, current.id)
    return MessageResponse(message="Note deleted.")
