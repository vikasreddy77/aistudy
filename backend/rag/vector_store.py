"""ChromaDB persistence layer.

Each chunk is stored with metadata (document id, page, chunk index) so results
can be filtered per document and always cite the source page. Documents are kept
strictly separate: every query is scoped by an explicit ``document_id`` filter.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any

from backend.config import settings
from backend.rag.embeddings import get_embedder
from backend.utils.errors import AppError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)


class VectorStoreError(AppError):
    status_code = 500
    code = "vector_store_error"


@dataclass
class RetrievedChunk:
    text: str
    document_id: int
    page: int
    chunk_index: int
    score: float  # cosine similarity in [-1, 1]


def vector_id(document_id: int, chunk_index: int) -> str:
    return f"doc{document_id}_chunk{chunk_index}"


class VectorStore:
    _instance: "VectorStore | None" = None
    # Re-entrant so ``collection`` can acquire it and then call the ``client``
    # property (which acquires the same lock) without dead-locking.
    _lock = threading.RLock()

    def __init__(self) -> None:
        self._client = None
        self._collection = None

    @classmethod
    def instance(cls) -> "VectorStore":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    # ------------------------------------------------------------------ #
    # ChromaDB's PersistentClient is *not* safe to instantiate concurrently
    # from multiple threads (a class-level registry race).  All creation is
    # serialised behind ``_lock`` and, ideally, warmed up once at startup on
    # the main thread (see ``warmup``).
    @property
    def client(self):
        with self._lock:
            if self._client is None:
                try:
                    import chromadb
                    from chromadb.config import Settings as ChromaSettings

                    self._client = chromadb.PersistentClient(
                        path=str(settings.chroma_dir),
                        settings=ChromaSettings(anonymized_telemetry=False, allow_reset=True),
                    )
                except Exception as exc:  # pragma: no cover
                    raise VectorStoreError("Failed to initialise ChromaDB", context={"error": str(exc)}) from exc
            return self._client

    @property
    def collection(self):
        with self._lock:
            if self._collection is None:
                try:
                    self._collection = self.client.get_or_create_collection(
                        name=settings.chroma_collection,
                        metadata={"hnsw:space": "cosine"},
                    )
                except Exception as exc:  # pragma: no cover
                    raise VectorStoreError("Failed to open vector collection", context={"error": str(exc)}) from exc
            return self._collection

    def warmup(self) -> None:
        """Force-create the client and collection on the current thread.

        Called once from the app startup so the first (and therefore racy)
        ChromaDB initialisation happens on a single thread before any upload
        threads run.
        """
        _ = self.collection

    # ------------------------------------------------------------------ #
    def add_chunks(
        self,
        document_id: int,
        chunks: list[dict[str, Any]],
        *,
        batch_size: int = 128,
    ) -> int:
        """Embed and store chunks.

        ``chunks`` items must contain ``chunk_index``, ``page_number`` and ``text``.
        """
        if not chunks:
            return 0
        embedder = get_embedder()
        collection = self.collection
        added = 0

        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            texts = [c["text"] for c in batch]
            vectors = embedder.encode(texts)
            collection.upsert(
                ids=[vector_id(document_id, c["chunk_index"]) for c in batch],
                embeddings=[v.tolist() for v in vectors],
                documents=texts,
                metadatas=[
                    {
                        "document_id": int(document_id),
                        "page": int(c["page_number"]),
                        "chunk_index": int(c["chunk_index"]),
                        "char_count": int(c.get("char_count", len(c["text"]))),
                    }
                    for c in batch
                ],
            )
            added += len(batch)
            logger.debug("Stored %s/%s chunks for document %s", added, len(chunks), document_id)
        return added

    # ------------------------------------------------------------------ #
    def query(
        self,
        query_text: str,
        document_ids: list[int] | None = None,
        *,
        top_k: int | None = None,
        min_score: float | None = None,
    ) -> list[RetrievedChunk]:
        """Return the most similar chunks, optionally scoped to documents."""
        top_k = top_k or settings.retrieval_top_k
        min_score = settings.retrieval_min_score if min_score is None else min_score

        where: dict[str, Any] | None = None
        if document_ids:
            where = {"document_id": {"$in": [int(d) for d in document_ids]}}

        embedder = get_embedder()
        query_vec = embedder.encode(query_text)[0].tolist()

        collection = self.collection
        try:
            result = collection.query(
                query_embeddings=[query_vec],
                n_results=max(top_k, 1),
                where=where,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:
            raise VectorStoreError("Vector search failed", context={"error": str(exc)}) from exc

        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]

        retrieved: list[RetrievedChunk] = []
        for text, meta, distance in zip(documents, metadatas, distances):
            # Chroma cosine distance = 1 - cosine similarity
            score = 1.0 - float(distance)
            if score < min_score:
                continue
            retrieved.append(
                RetrievedChunk(
                    text=text,
                    document_id=int(meta.get("document_id", 0)),
                    page=int(meta.get("page", 0)),
                    chunk_index=int(meta.get("chunk_index", 0)),
                    score=score,
                )
            )
        return retrieved

    # ------------------------------------------------------------------ #
    def delete_document(self, document_id: int) -> None:
        try:
            self.collection.delete(where={"document_id": int(document_id)})
        except Exception as exc:  # pragma: no cover
            logger.warning("Failed to delete vectors for document %s: %s", document_id, exc)

    def count(self) -> int:
        try:
            return int(self.collection.count())
        except Exception:
            return 0


def get_vector_store() -> VectorStore:
    return VectorStore.instance()
