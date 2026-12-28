"""Dashboard, analytics and system routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database.session import get_db
from backend.models.user import User
from backend.schemas.dashboard import DashboardOut
from backend.services import dashboard_service
from backend.utils.security import get_current_user

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(
    db: Session = Depends(get_db), current: User = Depends(get_current_user)
) -> DashboardOut:
    return DashboardOut(**dashboard_service.compute_dashboard(db, current.id))


@router.get("/system/status")
def system_status() -> dict:
    """Public capability probe used by the UI to show an AI-disabled banner."""
    return {
        "app_name": settings.app_name,
        "ai_enabled": settings.ai_enabled,
        "model": settings.groq_model if settings.ai_enabled else None,
        "embedding_model": settings.embedding_model,
        "ocr_enabled": settings.ocr_enabled,
        "max_upload_mb": settings.max_upload_mb,
    }
