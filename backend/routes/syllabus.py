"""Syllabus matching routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.user import User
from backend.schemas.study import SyllabusAnalysisOut, SyllabusMatchRequest
from backend.services import syllabus_service
from backend.utils.security import get_current_user

router = APIRouter(prefix="/api/syllabus", tags=["syllabus"])


@router.post("/match", response_model=SyllabusAnalysisOut)
def match_syllabus(
    payload: SyllabusMatchRequest,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> SyllabusAnalysisOut:
    analysis = syllabus_service.match(
        db, current.id, payload.material_document_id, payload.syllabus_document_id
    )
    return SyllabusAnalysisOut.model_validate(analysis)


@router.get("", response_model=list[SyllabusAnalysisOut])
def list_analyses(
    db: Session = Depends(get_db), current: User = Depends(get_current_user)
) -> list[SyllabusAnalysisOut]:
    return [SyllabusAnalysisOut.model_validate(a) for a in syllabus_service.list_analyses(db, current.id)]


@router.get("/{analysis_id}", response_model=SyllabusAnalysisOut)
def get_analysis(
    analysis_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> SyllabusAnalysisOut:
    return SyllabusAnalysisOut.model_validate(syllabus_service.get_analysis(db, analysis_id, current.id))
