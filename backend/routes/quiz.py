"""Quiz generation, retrieval, submission and analytics routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.user import User
from backend.schemas.document import MessageResponse
from backend.schemas.study import (
    QuizAnswerResult,
    QuizAttemptOut,
    QuizGenerateRequest,
    QuizListItem,
    QuizOut,
    QuizResultOut,
    QuizSubmitRequest,
)
from backend.services import quiz_service
from backend.utils.security import get_current_user

router = APIRouter(prefix="/api/quizzes", tags=["quizzes"])


@router.post("", response_model=QuizOut)
def generate_quiz(
    payload: QuizGenerateRequest,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> QuizOut:
    quiz = quiz_service.generate(
        db,
        current.id,
        payload.document_ids,
        num_questions=payload.num_questions,
        question_types=payload.question_types,
        difficulty=payload.difficulty,
        topic=payload.topic,
        timer_minutes=payload.timer_minutes,
        title=payload.title,
    )
    return QuizOut.model_validate(quiz)


@router.get("", response_model=list[QuizListItem])
def list_quizzes(
    db: Session = Depends(get_db), current: User = Depends(get_current_user)
) -> list[QuizListItem]:
    quizzes = quiz_service.list_quizzes(db, current.id)
    return [
        QuizListItem(
            id=q.id,
            title=q.title,
            topic=q.topic,
            difficulty=q.difficulty,
            question_count=q.question_count,
            document_id=q.document_id,
            created_at=q.created_at,
        )
        for q in quizzes
    ]


@router.get("/{quiz_id}", response_model=QuizOut)
def get_quiz(
    quiz_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> QuizOut:
    # Questions are returned WITHOUT the correct answer / explanation so the
    # client cannot leak answers before submission.
    quiz = quiz_service.get_quiz(db, quiz_id, current.id)
    data = QuizOut.model_validate(quiz)
    for question in data.questions:
        question.explanation = ""
    return data


@router.post("/{quiz_id}/submit", response_model=QuizResultOut)
def submit_quiz(
    quiz_id: int,
    payload: QuizSubmitRequest,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> QuizResultOut:
    result = quiz_service.submit(
        db,
        current.id,
        quiz_id,
        [a.model_dump() for a in payload.answers],
        payload.time_taken_seconds,
    )
    return QuizResultOut(
        attempt=QuizAttemptOut.model_validate(result["attempt"]),
        results=[QuizAnswerResult(**r) for r in result["results"]],
    )


@router.get("/attempts/{attempt_id}", response_model=QuizResultOut)
def get_attempt(
    attempt_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> QuizResultOut:
    result = quiz_service.attempt_result(db, attempt_id, current.id)
    return QuizResultOut(
        attempt=QuizAttemptOut.model_validate(result["attempt"]),
        results=[QuizAnswerResult(**r) for r in result["results"]],
    )


@router.delete("/{quiz_id}", response_model=MessageResponse)
def delete_quiz(
    quiz_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> MessageResponse:
    quiz_service.delete_quiz(db, quiz_id, current.id)
    return MessageResponse(message="Quiz deleted.")
