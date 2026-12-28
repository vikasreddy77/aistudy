"""Study-activity logging used by the dashboard feed."""
from __future__ import annotations

from sqlalchemy.orm import Session

from backend.models.activity import StudyActivity
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)


def log_activity(
    db: Session,
    user_id: int,
    activity_type: str,
    description: str,
    *,
    document_id: int | None = None,
    meta: dict | None = None,
    commit: bool = True,
) -> StudyActivity:
    activity = StudyActivity(
        user_id=user_id,
        activity_type=activity_type,
        description=description[:512],
        document_id=document_id,
        meta=meta or {},
    )
    db.add(activity)
    if commit:
        db.commit()
        db.refresh(activity)
    return activity


def recent_activities(db: Session, user_id: int, limit: int = 15) -> list[StudyActivity]:
    return (
        db.query(StudyActivity)
        .filter(StudyActivity.user_id == user_id)
        .order_by(StudyActivity.created_at.desc(), StudyActivity.id.desc())
        .limit(limit)
        .all()
    )
