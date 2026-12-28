"""Syllabus vs. study-material coverage analysis using semantic similarity.

Topics are extracted from the syllabus text and matched against the material's
vector index with MiniLM embeddings (cosine similarity) - not keyword matching.
"""
from __future__ import annotations

import re

from sqlalchemy.orm import Session

from backend.models.activity import SyllabusAnalysis
from backend.models.document import DocumentPage
from backend.rag.vector_store import get_vector_store
from backend.services.activity_service import log_activity
from backend.services.document_service import get_document
from backend.utils.errors import ValidationError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)

# Cosine-similarity band used to classify each syllabus topic.
COVERED_THRESHOLD = 0.55
PARTIAL_THRESHOLD = 0.38
MAX_TOPICS = 120

_BULLET_RE = re.compile(r"^\s*(?:[-*•·o]|\(?\d+[\).\]]|[IVXLC]+[\).]|[a-z][\).])\s*", re.IGNORECASE)
_WS_RE = re.compile(r"\s+")
_UNIT_RE = re.compile(
    r"\b(unit|chapter|module|topic|section|week|part)\b\s*[-:#]?\s*(\d+|[IVXLC]+)?",
    re.IGNORECASE,
)


def extract_topics(text: str) -> list[str]:
    """Turn syllabus text into a de-duplicated list of topic strings."""
    topics: list[str] = []
    seen: set[str] = set()

    for raw_line in text.split("\n"):
        line = _BULLET_RE.sub("", raw_line.strip())
        line = _WS_RE.sub(" ", line).strip(" .,:;-")
        if not (3 <= len(line) <= 180):
            continue
        if not re.search(r"[A-Za-z\u3040-\u30ff\u4e00-\u9fff]", line):
            continue
        key = line.lower()
        if key in seen:
            continue
        seen.add(key)
        topics.append(line)
        if len(topics) >= MAX_TOPICS:
            break
    return topics


def _suggestions(results: list[dict]) -> list[str]:
    missing = [r["topic"] for r in results if r["status"] == "missing"]
    partial = [r["topic"] for r in results if r["status"] == "partially_covered"]
    suggestions: list[str] = []
    for topic in missing[:10]:
        suggestions.append(
            f"'{topic}' is not covered in the study material - source additional notes or references."
        )
    for topic in partial[:10]:
        suggestions.append(
            f"'{topic}' is only partially covered - revise the related pages and expand your notes."
        )
    if not missing and not partial:
        suggestions.append(
            "Great news - the study material appears to cover every topic in the syllabus."
        )
    # Enrich with a short AI-generated study action plan when Groq is configured.
    try:
        from backend.config import settings
        if settings.ai_enabled and (missing or partial):
            from backend.ai.groq_client import groq_client
            summary = (
                f"Missing syllabus topics ({len(missing)}): {', '.join(missing[:12]) or 'none'}.\n"
                f"Partially covered topics ({len(partial)}): {', '.join(partial[:12]) or 'none'}."
            )
            data = groq_client.chat_json(
                [
                    {
                        "role": "system",
                        "content": (
                            "You are a concise study coach. Give 3-5 specific, actionable study recommendations "
                            "for the missing/partial syllabus topics. Return JSON: {\"tips\": [\"...\"]}."
                        ),
                    },
                    {"role": "user", "content": summary},
                ],
                temperature=0.3,
                max_tokens=512,
            )
            tips = data.get("tips") if isinstance(data, dict) else None
            if isinstance(tips, list):
                ai_tips = [str(t).strip() for t in tips if str(t).strip()]
                if ai_tips:
                    return ai_tips[:6]
    except Exception as exc:  # pragma: no cover - optional enrichment
        logger.debug("AI syllabus suggestions skipped: %s", exc)
    return suggestions


def match(db: Session, user_id: int, material_document_id: int, syllabus_document_id: int) -> SyllabusAnalysis:
    material = get_document(db, material_document_id, user_id)
    syllabus = get_document(db, syllabus_document_id, user_id)

    if material.status != "ready" or syllabus.status != "ready":
        raise ValidationError("Both documents must be fully processed before matching.")
    if material.id == syllabus.id:
        raise ValidationError("Please select two different documents.")

    syllabus_pages = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_id == syllabus.id)
        .order_by(DocumentPage.page_number)
        .all()
    )
    syllabus_text = "\n".join(p.text for p in syllabus_pages)
    if not syllabus_text.strip():
        raise ValidationError("The syllabus document contains no readable text.")

    topics = extract_topics(syllabus_text)
    if not topics:
        raise ValidationError(
            "No topics could be extracted from the syllabus. Make sure it is a topic/outline document."
        )

    store = get_vector_store()
    results: list[dict] = []
    covered = partial = 0

    for topic in topics:
        hits = store.query(topic, [material.id], top_k=3, min_score=0.0)
        best = max((h.score for h in hits), default=0.0)
        pages = sorted({h.page for h in hits if h.score >= PARTIAL_THRESHOLD})

        if best >= COVERED_THRESHOLD:
            status = "covered"
            covered += 1
            note = f"Well covered (similarity {best:.0%})."
        elif best >= PARTIAL_THRESHOLD:
            status = "partially_covered"
            partial += 1
            note = f"Partially covered (similarity {best:.0%})."
        else:
            status = "missing"
            note = f"Not found in the material (best similarity {best:.0%})."

        results.append(
            {
                "topic": topic,
                "status": status,
                "similarity": round(best, 4),
                "matched_pages": pages,
                "note": note,
            }
        )

    total = len(results)
    coverage = round(((covered + 0.5 * partial) / total) * 100, 2) if total else 0.0
    suggestions = _suggestions(results)

    analysis = SyllabusAnalysis(
        user_id=user_id,
        material_document_id=material.id,
        syllabus_document_id=syllabus.id,
        coverage_percentage=coverage,
        result={
            "topics": results,
            "counts": {
                "total": total,
                "covered": covered,
                "partially_covered": partial,
                "missing": total - covered - partial,
            },
            "thresholds": {"covered": COVERED_THRESHOLD, "partial": PARTIAL_THRESHOLD},
            "material": {"id": material.id, "name": material.original_filename},
            "syllabus": {"id": syllabus.id, "name": syllabus.original_filename},
        },
        suggestions=suggestions,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    log_activity(
        db, user_id, "syllabus_matched",
        f"Matched '{material.original_filename}' against '{syllabus.original_filename}' "
        f"({coverage:.0f}% coverage)",
        document_id=material.id,
        meta={"coverage": coverage, "missing": total - covered - partial},
    )
    return analysis


def list_analyses(db: Session, user_id: int) -> list[SyllabusAnalysis]:
    return (
        db.query(SyllabusAnalysis)
        .filter(SyllabusAnalysis.user_id == user_id)
        .order_by(SyllabusAnalysis.created_at.desc())
        .all()
    )


def get_analysis(db: Session, analysis_id: int, user_id: int) -> SyllabusAnalysis:
    from backend.utils.errors import NotFoundError

    analysis = db.get(SyllabusAnalysis, analysis_id)
    if analysis is None or analysis.user_id != user_id:
        raise NotFoundError(f"Syllabus analysis {analysis_id} was not found.")
    return analysis
