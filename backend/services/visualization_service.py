"""Visualization + knowledge-graph generation service."""
from __future__ import annotations

from sqlalchemy.orm import Session

from backend.ai.ai_service import generate_knowledge_graph, generate_visualization
from backend.models.activity import KnowledgeGraph, Visualization
from backend.rag.retriever import get_document_digest, retrieve_context
from backend.rag.retriever import build_context_block
from backend.schemas.study import VIZ_TYPES
from backend.services.activity_service import log_activity
from backend.services.document_service import get_document_ids_for_user
from backend.utils.errors import NotFoundError, ValidationError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)


def _focused_digest(db: Session, valid_ids: list[int], topic: str | None) -> str:
    """When a topic is given, bias the digest towards matching chunks."""
    if not topic:
        return get_document_digest(db, valid_ids, strategy="spread")
    chunks = retrieve_context(db, topic, valid_ids, top_k=12)
    if chunks:
        return build_context_block(chunks, max_chars=14000)
    return get_document_digest(db, valid_ids, strategy="spread")


def generate(db: Session, user_id: int, document_ids: list[int], viz_type: str, topic: str | None) -> Visualization:
    if viz_type not in VIZ_TYPES:
        raise ValidationError(f"Unknown visualization type '{viz_type}'. Allowed: {', '.join(VIZ_TYPES)}")
    clean_topic = (topic or "").strip() or None
    valid_ids = get_document_ids_for_user(db, user_id, document_ids) if document_ids else []
    if not valid_ids and not clean_topic:
        raise ValidationError("Please select at least one document or enter a topic.")
    digest = _focused_digest(db, valid_ids, clean_topic) if valid_ids else ""

    result = generate_visualization(digest, viz_type, clean_topic)
    spec = {
        "description": result.get("description", ""),
        "nodes": result["nodes"],
        "edges": result["edges"],
        "mermaid": result.get("mermaid", ""),
    }
    viz = Visualization(
        user_id=user_id,
        document_id=valid_ids[0] if valid_ids else None,
        viz_type=viz_type,
        title=result["title"][:500],
        topic=clean_topic,
        spec=spec,
    )
    db.add(viz)
    db.commit()
    db.refresh(viz)

    log_activity(
        db, user_id, "visualization_generated",
        f"Created a {viz_type.replace('_', ' ')}: {viz.title}",
        document_id=valid_ids[0] if valid_ids else None,
        meta={"nodes": len(result["nodes"]), "edges": len(result["edges"]), "general_ai": not valid_ids},
    )
    return viz


def list_visualizations(db: Session, user_id: int, document_id: int | None = None) -> list[Visualization]:
    query = db.query(Visualization).filter(Visualization.user_id == user_id)
    if document_id is not None:
        query = query.filter(Visualization.document_id == document_id)
    return query.order_by(Visualization.created_at.desc()).all()


def get_visualization(db: Session, viz_id: int, user_id: int) -> Visualization:
    viz = db.get(Visualization, viz_id)
    if viz is None or viz.user_id != user_id:
        raise NotFoundError(f"Visualization {viz_id} was not found.")
    return viz


def delete_visualization(db: Session, viz_id: int, user_id: int) -> None:
    viz = get_visualization(db, viz_id, user_id)
    db.delete(viz)
    db.commit()


# --------------------------------------------------------------------------- #
# Knowledge graph
# --------------------------------------------------------------------------- #
def generate_graph(db: Session, user_id: int, document_ids: list[int], topic: str | None) -> KnowledgeGraph:
    clean_topic = (topic or "").strip() or None
    valid_ids = get_document_ids_for_user(db, user_id, document_ids) if document_ids else []
    if not valid_ids and not clean_topic:
        raise ValidationError("Please select at least one document or enter a topic.")
    digest = _focused_digest(db, valid_ids, clean_topic) if valid_ids else ""
    result = generate_knowledge_graph(digest, clean_topic)

    graph = KnowledgeGraph(
        user_id=user_id,
        document_id=valid_ids[0] if valid_ids else None,
        title=result["title"][:500],
        nodes=result["nodes"],
        edges=result["edges"],
        summary=result.get("summary") or None,
    )
    db.add(graph)
    db.commit()
    db.refresh(graph)

    log_activity(
        db, user_id, "knowledge_graph_generated",
        f"Built a knowledge graph: {graph.title}",
        document_id=valid_ids[0] if valid_ids else None,
        meta={"nodes": len(result["nodes"]), "edges": len(result["edges"]), "general_ai": not valid_ids},
    )
    return graph


def list_graphs(db: Session, user_id: int, document_id: int | None = None) -> list[KnowledgeGraph]:
    query = db.query(KnowledgeGraph).filter(KnowledgeGraph.user_id == user_id)
    if document_id is not None:
        query = query.filter(KnowledgeGraph.document_id == document_id)
    return query.order_by(KnowledgeGraph.created_at.desc()).all()


def get_graph(db: Session, graph_id: int, user_id: int) -> KnowledgeGraph:
    graph = db.get(KnowledgeGraph, graph_id)
    if graph is None or graph.user_id != user_id:
        raise NotFoundError(f"Knowledge graph {graph_id} was not found.")
    return graph


def delete_graph(db: Session, graph_id: int, user_id: int) -> None:
    graph = get_graph(db, graph_id, user_id)
    db.delete(graph)
    db.commit()
