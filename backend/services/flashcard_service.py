"""Flashcard generation and spaced-revision service."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.ai.ai_service import generate_flashcards
from backend.models.flashcard import Flashcard, FlashcardStatus
from backend.rag.retriever import build_context_block, get_document_digest, retrieve_context
from backend.services.activity_service import log_activity
from backend.services.document_service import get_document_ids_for_user
from backend.utils.errors import NotFoundError, ValidationError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)

VALID_STATUS = {
    FlashcardStatus.NEW,
    FlashcardStatus.LEARNING,
    FlashcardStatus.LEARNED,
    FlashcardStatus.DIFFICULT,
}


def generate(db: Session, user_id: int, document_ids: list[int], num_cards: int, topic: str | None) -> list[Flashcard]:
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

    cards = generate_flashcards(digest, num_cards, clean_topic)

    created: list[Flashcard] = []
    for card in cards:
        flashcard = Flashcard(
            user_id=user_id,
            document_id=valid_ids[0] if valid_ids else None,
            front=card["front"],
            back=card["back"],
            keywords=card.get("keywords", []),
            topic=card.get("topic") or clean_topic,
            source_page=card.get("source_page"),
            status=FlashcardStatus.NEW,
        )
        db.add(flashcard)
        created.append(flashcard)
    db.commit()
    for card in created:
        db.refresh(card)

    log_activity(
        db, user_id, "flashcards_generated",
        f"Generated {len(created)} flashcards",
        document_id=valid_ids[0] if valid_ids else None,
        meta={"count": len(created), "general_ai": not valid_ids},
    )
    return created


def list_flashcards(
    db: Session,
    user_id: int,
    *,
    document_id: int | None = None,
    status: str | None = None,
    revision_mode: bool = False,
) -> list[Flashcard]:
    query = db.query(Flashcard).filter(Flashcard.user_id == user_id)
    if document_id is not None:
        query = query.filter(Flashcard.document_id == document_id)
    if status:
        if status not in VALID_STATUS:
            raise ValidationError(f"Unknown flashcard status '{status}'.")
        query = query.filter(Flashcard.status == status)

    if revision_mode:
        # Difficult first, then not-yet-learned, then the rest.
        order = {
            FlashcardStatus.DIFFICULT: 0,
            FlashcardStatus.NEW: 1,
            FlashcardStatus.LEARNING: 2,
            FlashcardStatus.LEARNED: 3,
        }
        cards = query.all()
        return sorted(cards, key=lambda c: (order.get(c.status, 9), c.review_count))
    return query.order_by(Flashcard.created_at.desc(), Flashcard.id.desc()).all()


def get_flashcard(db: Session, card_id: int, user_id: int) -> Flashcard:
    card = db.get(Flashcard, card_id)
    if card is None or card.user_id != user_id:
        raise NotFoundError(f"Flashcard {card_id} was not found.")
    return card


def review(db: Session, card_id: int, user_id: int, status: str) -> Flashcard:
    if status not in VALID_STATUS:
        raise ValidationError(f"Unknown flashcard status '{status}'.")
    card = get_flashcard(db, card_id, user_id)
    card.status = status
    card.review_count += 1
    card.last_reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(card)
    return card


def delete_flashcard(db: Session, card_id: int, user_id: int) -> None:
    card = get_flashcard(db, card_id, user_id)
    db.delete(card)
    db.commit()


def stats(db: Session, user_id: int) -> dict[str, int]:
    rows = (
        db.query(Flashcard.status, func.count(Flashcard.id))
        .filter(Flashcard.user_id == user_id)
        .group_by(Flashcard.status)
        .all()
    )
    counts = {status: count for status, count in rows}
    return {
        "total": sum(counts.values()),
        "new": counts.get(FlashcardStatus.NEW, 0),
        "learning": counts.get(FlashcardStatus.LEARNING, 0),
        "learned": counts.get(FlashcardStatus.LEARNED, 0),
        "difficult": counts.get(FlashcardStatus.DIFFICULT, 0),
    }
