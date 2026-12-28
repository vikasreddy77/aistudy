"""Dashboard / learning-analytics aggregation from real database data."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from backend.database.base import utcnow
from backend.models.activity import (
    KnowledgeGraph,
    StudyActivity,
    SyllabusAnalysis,
    Visualization,
)
from backend.models.document import Chunk, Document, DocumentStatus
from backend.models.flashcard import Flashcard, FlashcardStatus
from backend.models.note import Note
from backend.models.quiz import Quiz, QuizAnswer, QuizAttempt
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)

WEAK_THRESHOLD = 60.0
STRONG_THRESHOLD = 80.0


def _study_streak(db: Session, user_id: int) -> int:
    rows = (
        db.query(func.date(StudyActivity.created_at))
        .filter(StudyActivity.user_id == user_id)
        .distinct()
        .all()
    )
    days = {r[0] for r in rows if r[0]}
    if not days:
        return 0

    today = utcnow().date()
    streak = 0
    cursor = today
    # Allow the streak to start today or yesterday.
    if cursor.isoformat() not in days and (cursor - timedelta(days=1)).isoformat() not in days:
        return 0
    if cursor.isoformat() not in days:
        cursor -= timedelta(days=1)
    while cursor.isoformat() in days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def _topic_stats(db: Session, user_id: int) -> list[dict]:
    correct_expr = func.sum(case((QuizAnswer.is_correct.is_(True), 1), else_=0))
    rows = (
        db.query(
            QuizAnswer.topic,
            func.count(QuizAnswer.id).label("attempts"),
            correct_expr.label("correct"),
        )
        .join(QuizAttempt, QuizAnswer.attempt_id == QuizAttempt.id)
        .filter(QuizAttempt.user_id == user_id, QuizAnswer.topic.isnot(None))
        .group_by(QuizAnswer.topic)
        .all()
    )
    stats: list[dict] = []
    for topic, attempts, correct in rows:
        attempts = int(attempts or 0)
        correct = int(correct or 0)
        stats.append(
            {
                "topic": topic,
                "attempts": attempts,
                "accuracy": round((correct / attempts) * 100, 2) if attempts else 0.0,
            }
        )
    return stats


def compute_dashboard(db: Session, user_id: int, activity_limit: int = 12) -> dict:
    # ---- documents -------------------------------------------------------- #
    doc_rows = (
        db.query(Document.status, func.count(Document.id))
        .filter(Document.user_id == user_id)
        .group_by(Document.status)
        .all()
    )
    documents_by_status = {status: count for status, count in doc_rows}
    total_documents = sum(documents_by_status.values())
    ready_documents = documents_by_status.get(DocumentStatus.READY, 0)

    total_pages = (
        db.query(func.coalesce(func.sum(Document.page_count), 0))
        .filter(Document.user_id == user_id)
        .scalar()
        or 0
    )
    total_chunks = (
        db.query(func.count(Chunk.id))
        .join(Document, Chunk.document_id == Document.id)
        .filter(Document.user_id == user_id)
        .scalar()
        or 0
    )

    # ---- notes / quizzes / flashcards ------------------------------------ #
    total_notes = db.query(func.count(Note.id)).filter(Note.user_id == user_id).scalar() or 0
    total_quizzes = db.query(func.count(Quiz.id)).filter(Quiz.user_id == user_id).scalar() or 0
    total_visualizations = (
        db.query(func.count(Visualization.id)).filter(Visualization.user_id == user_id).scalar() or 0
    )
    total_graphs = (
        db.query(func.count(KnowledgeGraph.id)).filter(KnowledgeGraph.user_id == user_id).scalar() or 0
    )
    total_syllabus = (
        db.query(func.count(SyllabusAnalysis.id)).filter(SyllabusAnalysis.user_id == user_id).scalar() or 0
    )

    attempt_stats = (
        db.query(
            func.count(QuizAttempt.id),
            func.coalesce(func.avg(QuizAttempt.percentage), 0.0),
            func.coalesce(func.max(QuizAttempt.percentage), 0.0),
        )
        .filter(QuizAttempt.user_id == user_id)
        .one()
    )
    total_attempts, avg_score, best_score = int(attempt_stats[0] or 0), float(attempt_stats[1] or 0), float(attempt_stats[2] or 0)

    fc_rows = (
        db.query(Flashcard.status, func.count(Flashcard.id))
        .filter(Flashcard.user_id == user_id)
        .group_by(Flashcard.status)
        .all()
    )
    fc_counts = {status: count for status, count in fc_rows}
    total_flashcards = sum(fc_counts.values())
    learned = fc_counts.get(FlashcardStatus.LEARNED, 0)
    difficult = fc_counts.get(FlashcardStatus.DIFFICULT, 0)

    # ---- composite learning progress ------------------------------------- #
    components: list[tuple[float, float]] = []  # (weight, value 0..100)
    if total_attempts:
        components.append((0.45, avg_score))
    if total_flashcards:
        master = ((learned + 0.5 * fc_counts.get(FlashcardStatus.LEARNING, 0)) / total_flashcards) * 100
        components.append((0.35, master))
    if total_documents:
        components.append((0.20, (ready_documents / total_documents) * 100))
    if components:
        weight_sum = sum(w for w, _ in components)
        learning_progress = round(sum(w * v for w, v in components) / weight_sum, 2)
    else:
        learning_progress = 0.0

    # ---- topics ----------------------------------------------------------- #
    topic_stats = _topic_stats(db, user_id)
    weak_topics = sorted(
        [t for t in topic_stats if t["accuracy"] < WEAK_THRESHOLD], key=lambda t: t["accuracy"]
    )[:8]
    strong_topics = sorted(
        [t for t in topic_stats if t["accuracy"] >= STRONG_THRESHOLD], key=lambda t: -t["accuracy"]
    )[:8]

    # ---- score history ---------------------------------------------------- #
    history_rows = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.created_at.desc())
        .limit(20)
        .all()
    )
    score_history = [
        {
            "label": a.created_at.strftime("%b %d, %H:%M"),
            "value": round(a.percentage, 2),
        }
        for a in reversed(history_rows)
    ]

    # ---- recent activity -------------------------------------------------- #
    recent = (
        db.query(StudyActivity)
        .filter(StudyActivity.user_id == user_id)
        .order_by(StudyActivity.created_at.desc(), StudyActivity.id.desc())
        .limit(activity_limit)
        .all()
    )

    return {
        "stats": {
            "total_documents": total_documents,
            "ready_documents": ready_documents,
            "total_pages": int(total_pages),
            "total_chunks": int(total_chunks),
            "total_notes": int(total_notes),
            "total_quizzes": int(total_quizzes),
            "total_quiz_attempts": total_attempts,
            "average_quiz_score": round(avg_score, 2),
            "best_quiz_score": round(best_score, 2),
            "total_flashcards": total_flashcards,
            "learned_flashcards": learned,
            "difficult_flashcards": difficult,
            "learning_progress": learning_progress,
            "study_streak_days": _study_streak(db, user_id),
            "total_visualizations": int(total_visualizations),
            "total_knowledge_graphs": int(total_graphs),
            "total_syllabus_analyses": int(total_syllabus),
        },
        "weak_topics": weak_topics,
        "strong_topics": strong_topics,
        "recent_activities": recent,
        "score_history": score_history,
        "documents_by_status": documents_by_status,
    }
