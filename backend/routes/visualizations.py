"""AI visualization (charts / diagrams) routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.user import User
from backend.schemas.document import MessageResponse
from backend.schemas.study import VisualizationOut, VisualizationRequest, VIZ_TYPES
from backend.services import visualization_service
from backend.utils.errors import ValidationError
from backend.utils.security import get_current_user

router = APIRouter(prefix="/api/visualizations", tags=["visualizations"])


@router.get("/types")
def list_types() -> dict[str, list[str]]:
    return {"types": list(VIZ_TYPES)}


@router.post("", response_model=VisualizationOut)
def generate_visualization(
    payload: VisualizationRequest,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> VisualizationOut:
    viz = visualization_service.generate(
        db, current.id, payload.document_ids, payload.viz_type, payload.topic
    )
    return VisualizationOut.model_validate(viz)


@router.get("", response_model=list[VisualizationOut])
def list_visualizations(
    document_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> list[VisualizationOut]:
    items = visualization_service.list_visualizations(db, current.id, document_id)
    return [VisualizationOut.model_validate(v) for v in items]


@router.get("/{viz_id}", response_model=VisualizationOut)
def get_visualization(
    viz_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> VisualizationOut:
    return VisualizationOut.model_validate(visualization_service.get_visualization(db, viz_id, current.id))


@router.delete("/{viz_id}", response_model=MessageResponse)
def delete_visualization(
    viz_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> MessageResponse:
    visualization_service.delete_visualization(db, viz_id, current.id)
    return MessageResponse(message="Visualization deleted.")
