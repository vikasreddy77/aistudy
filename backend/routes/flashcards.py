"""Flashcard generation and revision routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.user import User
from backend.schemas.document import MessageResponse
from backend.schemas.study import (
    FlashcardGenerateRequest,
    FlashcardOut,
    FlashcardReviewRequest,
    FlashcardStats,
)
from backend.services import flashcard_service
from backend.utils.security import get_current_user

router = APIRouter(prefix="/api/flashcards", tags=["flashcards"])


@router.post("", response_model=list[FlashcardOut])
def generate_flashcards(
    payload: FlashcardGenerateRequest,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> list[FlashcardOut]:
    cards = flashcard_service.generate(
        db, current.id, payload.document_ids, payload.num_cards, payload.topic
    )
    return [FlashcardOut.model_validate(c) for c in cards]


@router.get("", response_model=list[FlashcardOut])
def list_flashcards(
    document_id: int | None = Query(default=None),
    status: str | None = Query(default=None),
    revision_mode: bool = Query(default=False),
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> list[FlashcardOut]:
    cards = flashcard_service.list_flashcards(
        db, current.id, document_id=document_id, status=status, revision_mode=revision_mode
    )
    return [FlashcardOut.model_validate(c) for c in cards]


@router.get("/stats", response_model=FlashcardStats)
def flashcard_stats(
    db: Session = Depends(get_db), current: User = Depends(get_current_user)
) -> FlashcardStats:
    return FlashcardStats(**flashcard_service.stats(db, current.id))


@router.post("/{card_id}/review", response_model=FlashcardOut)
def review_flashcard(
    card_id: int,
    payload: FlashcardReviewRequest,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> FlashcardOut:
    card = flashcard_service.review(db, card_id, current.id, payload.status)
    return FlashcardOut.model_validate(card)


@router.delete("/{card_id}", response_model=MessageResponse)
def delete_flashcard(
    card_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> MessageResponse:
    flashcard_service.delete_flashcard(db, card_id, current.id)
    return MessageResponse(message="Flashcard deleted.")
