"""Knowledge-graph routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.user import User
from backend.schemas.document import MessageResponse
from backend.schemas.study import KnowledgeGraphOut, KnowledgeGraphRequest
from backend.services import visualization_service
from backend.utils.security import get_current_user

router = APIRouter(prefix="/api/knowledge-graph", tags=["knowledge-graph"])


@router.post("", response_model=KnowledgeGraphOut)
def generate_graph(
    payload: KnowledgeGraphRequest,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> KnowledgeGraphOut:
    graph = visualization_service.generate_graph(db, current.id, payload.document_ids, payload.topic)
    return KnowledgeGraphOut.model_validate(graph)


@router.get("", response_model=list[KnowledgeGraphOut])
def list_graphs(
    document_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> list[KnowledgeGraphOut]:
    graphs = visualization_service.list_graphs(db, current.id, document_id)
    return [KnowledgeGraphOut.model_validate(g) for g in graphs]


@router.get("/{graph_id}", response_model=KnowledgeGraphOut)
def get_graph(
    graph_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> KnowledgeGraphOut:
    return KnowledgeGraphOut.model_validate(visualization_service.get_graph(db, graph_id, current.id))


@router.delete("/{graph_id}", response_model=MessageResponse)
def delete_graph(
    graph_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> MessageResponse:
    visualization_service.delete_graph(db, graph_id, current.id)
    return MessageResponse(message="Knowledge graph deleted.")
