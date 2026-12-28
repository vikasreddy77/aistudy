"""High-level retrieval helpers used by every AI feature."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from backend.config import settings
from backend.models.document import Document
from backend.rag.vector_store import RetrievedChunk, get_vector_store


@dataclass
class ContextChunk:
    document_id: int
    document_name: str
    page: int
    text: str
    score: float

    def as_citation(self) -> dict:
        snippet = self.text.strip().replace("\n", " ")
        if len(snippet) > 280:
            snippet = snippet[:277].rstrip() + "..."
        return {
            "document_id": self.document_id,
            "document_name": self.document_name,
            "page": self.page,
            "snippet": snippet,
            "score": round(self.score, 4),
        }


def _document_names(db: Session, document_ids: list[int]) -> dict[int, str]:
    if not document_ids:
        return {}
    rows = db.query(Document.id, Document.original_filename, Document.title).filter(
        Document.id.in_(document_ids)
    ).all()
    return {r[0]: (r[2] or r[1]) for r in rows}


def retrieve_context(
    db: Session,
    query: str,
    document_ids: list[int],
    *,
    top_k: int | None = None,
    min_score: float | None = None,
) -> list[ContextChunk]:
    """Retrieve the most relevant chunks for ``query`` across ``document_ids``."""
    store = get_vector_store()
    raw: list[RetrievedChunk] = store.query(
        query, document_ids, top_k=top_k, min_score=min_score
    )
    names = _document_names(db, [c.document_id for c in raw] or document_ids)
    return [
        ContextChunk(
            document_id=c.document_id,
            document_name=names.get(c.document_id, f"Document {c.document_id}"),
            page=c.page,
            text=c.text,
            score=c.score,
        )
        for c in raw
    ]


def build_context_block(chunks: list[ContextChunk], *, max_chars: int = 12000) -> str:
    """Render retrieved chunks into a labelled context block for the LLM."""
    parts: list[str] = []
    used = 0
    for i, chunk in enumerate(chunks, start=1):
        header = f"[{i}] source=\"{chunk.document_name}\" page={chunk.page}"
        block = f"{header}\n{chunk.text.strip()}\n"
        if used + len(block) > max_chars:
            break
        parts.append(block)
        used += len(block)
    return "\n".join(parts)


def get_document_digest(
    db: Session,
    document_ids: list[int],
    *,
    max_chars: int = 16000,
    strategy: str = "spread",
) -> str:
    """Return a representative text digest of the given documents.

    ``spread`` samples pages evenly across the document so notes/quizzes cover
    the whole material rather than only the opening pages.
    """
    from backend.models.document import DocumentPage

    pages = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_id.in_(document_ids))
        .order_by(DocumentPage.document_id, DocumentPage.page_number)
        .all()
    )
    if not pages:
        return ""

    by_doc: dict[int, list[DocumentPage]] = {}
    for page in pages:
        by_doc.setdefault(page.document_id, []).append(page)

    names = _document_names(db, document_ids)
    per_doc_budget = max(max_chars // max(len(by_doc), 1), 2000)
    parts: list[str] = []

    for doc_id, doc_pages in by_doc.items():
        non_empty = [p for p in doc_pages if p.text.strip()]
        if not non_empty:
            continue
        block_lines = [f"===== DOCUMENT: {names.get(doc_id, doc_id)} (id={doc_id}) ====="]
        budget = per_doc_budget - len(block_lines[0])

        if strategy == "spread" and len(non_empty) > 0:
            # Take evenly spaced pages until the budget is exhausted.
            step = max(1, len(non_empty) // 20)
            sampled = non_empty[::step]
        else:
            sampled = non_empty

        for page in sampled:
            snippet = page.text.strip()
            entry = f"\n--- page {page.page_number} ---\n{snippet}\n"
            if budget - len(entry) < 0:
                break
            block_lines.append(entry)
            budget -= len(entry)
        parts.append("".join(block_lines))

    return "\n".join(parts)[: max_chars * 2]
