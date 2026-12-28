"""Quiz generation, evaluation and analytics service."""
from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.ai.ai_service import generate_quiz
from backend.models.quiz import Quiz, QuizAnswer, QuizAttempt, QuizQuestion
from backend.rag.retriever import build_context_block, get_document_digest, retrieve_context
from backend.services.activity_service import log_activity
from backend.services.document_service import get_document_ids_for_user
from backend.utils.errors import NotFoundError, ValidationError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)

VALID_TYPES = {"mcq", "truefalse", "fillblank", "short", "conceptual", "application"}
_WEAK_THRESHOLD = 60.0


# --------------------------------------------------------------------------- #
# Generation
# --------------------------------------------------------------------------- #
def generate(
    db: Session,
    user_id: int,
    document_ids: list[int],
    *,
    num_questions: int,
    question_types: list[str],
    difficulty: str,
    topic: str | None,
    timer_minutes: int = 0,
    title: str | None = None,
) -> Quiz:
    question_types = [t for t in question_types if t in VALID_TYPES] or ["mcq"]
    clean_topic = (topic or "").strip() or None
    valid_ids = get_document_ids_for_user(db, user_id, document_ids) if document_ids else []
    if not valid_ids and not clean_topic:
        raise ValidationError("Please select at least one document or enter a topic.")

    # A focused topic needs a retrieval-biased digest; whole-doc uses spread.
    if valid_ids:
        if clean_topic:
            chunks = retrieve_context(db, clean_topic, valid_ids, top_k=12)
            digest = build_context_block(chunks, max_chars=14000) if chunks else get_document_digest(db, valid_ids, strategy="spread")
        else:
            digest = get_document_digest(db, valid_ids, strategy="spread")
    else:
        digest = ""

    questions = generate_quiz(digest, num_questions, question_types, difficulty, clean_topic)

    quiz = Quiz(
        user_id=user_id,
        document_id=valid_ids[0] if valid_ids else None,
        title=(title or f"Quiz on {clean_topic or 'document'}")[:500],
        topic=clean_topic,
        difficulty=difficulty,
        timer_minutes=timer_minutes,
        question_count=len(questions),
        types=sorted({q["qtype"] for q in questions}),
    )
    db.add(quiz)
    db.commit()
    db.refresh(quiz)

    for index, q in enumerate(questions):
        db.add(
            QuizQuestion(
                quiz_id=quiz.id,
                order_index=index,
                qtype=q["qtype"],
                topic=q.get("topic"),
                question=q["question"],
                options=q.get("options", []),
                correct_answer=q["correct_answer"],
                explanation=q.get("explanation", ""),
                source_page=q.get("source_page"),
            )
        )
    db.commit()
    db.refresh(quiz)

    log_activity(
        db, user_id, "quiz_generated",
        f"Generated a {len(questions)}-question quiz",
        document_id=valid_ids[0] if valid_ids else None,
        meta={"types": quiz.types, "difficulty": difficulty, "general_ai": not valid_ids},
    )
    return quiz


# --------------------------------------------------------------------------- #
# Access
# --------------------------------------------------------------------------- #
def get_quiz(db: Session, quiz_id: int, user_id: int) -> Quiz:
    quiz = db.get(Quiz, quiz_id)
    if quiz is None or quiz.user_id != user_id:
        raise NotFoundError(f"Quiz {quiz_id} was not found.")
    return quiz


def list_quizzes(db: Session, user_id: int) -> list[Quiz]:
    return (
        db.query(Quiz)
        .filter(Quiz.user_id == user_id)
        .order_by(Quiz.created_at.desc())
        .all()
    )


def delete_quiz(db: Session, quiz_id: int, user_id: int) -> None:
    quiz = get_quiz(db, quiz_id, user_id)
    db.delete(quiz)
    db.commit()


# --------------------------------------------------------------------------- #
# Evaluation
# --------------------------------------------------------------------------- #
def _normalize(text: str) -> str:
    text = (text or "").strip().lower()
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text


def _is_correct(qtype: str, correct: str, user_answer: str, options: list[str]) -> bool:
    if not user_answer:
        return False
    if qtype in {"mcq", "truefalse"}:
        return _normalize(user_answer) == _normalize(correct) or user_answer.strip() == correct.strip()
    # Open-ended: normalised comparison with a containment tolerance.
    nc, nu = _normalize(correct), _normalize(user_answer)
    if not nc or not nu:
        return False
    if nc == nu:
        return True
    # Accept answers that contain the key phrase (>=70% of the correct tokens).
    correct_tokens = set(nc.split())
    user_tokens = set(nu.split())
    if not correct_tokens:
        return False
    overlap = len(correct_tokens & user_tokens) / len(correct_tokens)
    return overlap >= 0.7


def submit(
    db: Session,
    user_id: int,
    quiz_id: int,
    answers: list[dict],
    time_taken_seconds: int = 0,
) -> dict:
    quiz = get_quiz(db, quiz_id, user_id)
    questions = {q.id: q for q in quiz.questions}
    if not questions:
        raise ValidationError("This quiz has no questions.")

    answer_map = {int(a["question_id"]): str(a.get("answer", "")) for a in answers}
    results: list[dict] = []
    by_topic: dict[str, dict[str, int]] = {}
    by_type: dict[str, dict[str, int]] = {}
    correct_count = 0

    for question in quiz.questions:
        user_answer = answer_map.get(question.id, "")
        is_correct = _is_correct(
            question.qtype, question.correct_answer, user_answer, question.options or []
        )
        if is_correct:
            correct_count += 1

        topic = question.topic or "General"
        tstats = by_topic.setdefault(topic, {"correct": 0, "total": 0})
        tstats["total"] += 1
        tstats["correct"] += int(is_correct)

        typ = question.qtype
        ystats = by_type.setdefault(typ, {"correct": 0, "total": 0})
        ystats["total"] += 1
        ystats["correct"] += int(is_correct)

        results.append(
            {
                "question_id": question.id,
                "question": question.question,
                "qtype": question.qtype,
                "topic": question.topic,
                "user_answer": user_answer,
                "correct_answer": question.correct_answer,
                "is_correct": is_correct,
                "explanation": question.explanation,
                "options": question.options or [],
                "source_page": question.source_page,
            }
        )

    total = len(quiz.questions)
    percentage = round((correct_count / total) * 100, 2) if total else 0.0

    topic_breakdown = [
        {
            "topic": topic,
            "accuracy": round(stats["correct"] / stats["total"] * 100, 2),
            "attempts": stats["total"],
            "correct": stats["correct"],
        }
        for topic, stats in by_topic.items()
    ]
    type_breakdown = [
        {
            "type": typ,
            "accuracy": round(stats["correct"] / stats["total"] * 100, 2),
            "attempts": stats["total"],
            "correct": stats["correct"],
        }
        for typ, stats in by_type.items()
    ]
    weak_topics = [t["topic"] for t in topic_breakdown if t["accuracy"] < _WEAK_THRESHOLD]

    attempt = QuizAttempt(
        quiz_id=quiz.id,
        user_id=user_id,
        score=float(correct_count),
        total_questions=total,
        correct_count=correct_count,
        percentage=percentage,
        time_taken_seconds=max(0, int(time_taken_seconds)),
        submitted_at=datetime.now(timezone.utc),
        analysis={
            "by_topic": topic_breakdown,
            "by_type": type_breakdown,
            "average_time_per_question": round(time_taken_seconds / total, 2) if total else 0,
        },
        weak_topics=weak_topics,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    for r in results:
        db.add(
            QuizAnswer(
                attempt_id=attempt.id,
                question_id=r["question_id"],
                user_answer=r["user_answer"],
                is_correct=r["is_correct"],
                topic=r["topic"],
            )
        )
    db.commit()

    log_activity(
        db, user_id, "quiz_attempted",
        f"Scored {percentage}% on '{quiz.title}'",
        document_id=quiz.document_id,
        meta={"percentage": percentage, "correct": correct_count, "total": total},
    )
    return {"attempt": attempt, "results": results}


def get_attempt(db: Session, attempt_id: int, user_id: int) -> QuizAttempt:
    attempt = db.get(QuizAttempt, attempt_id)
    if attempt is None or attempt.user_id != user_id:
        raise NotFoundError(f"Quiz attempt {attempt_id} was not found.")
    return attempt


def attempt_result(db: Session, attempt_id: int, user_id: int) -> dict:
    attempt = get_attempt(db, attempt_id, user_id)
    quiz = db.get(Quiz, attempt.quiz_id)
    results = [
        {
            "question_id": a.question_id,
            "question": question.question,
            "qtype": question.qtype,
            "topic": question.topic,
            "user_answer": a.user_answer,
            "correct_answer": question.correct_answer,
            "is_correct": a.is_correct,
            "explanation": question.explanation,
            "options": question.options or [],
            "source_page": question.source_page,
        }
        for a in attempt.answers
        for question in [db.get(QuizQuestion, a.question_id)]
        if question is not None
    ]
    order = {q.id: q.order_index for q in quiz.questions} if quiz else {}
    results.sort(key=lambda r: order.get(r["question_id"], 0))
    return {"attempt": attempt, "results": results}
