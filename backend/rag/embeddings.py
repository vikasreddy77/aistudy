"""Sentence-Transformers embedding provider (MiniLM by default).

The model is loaded lazily on first use and cached for the process lifetime.
"""
from __future__ import annotations

import threading
import time

import numpy as np

from backend.config import settings
from backend.utils.errors import AppError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)


class EmbeddingError(AppError):
    status_code = 500
    code = "embedding_error"


class EmbeddingModel:
    """Thin singleton wrapper around a sentence-transformers model."""

    _instance: "EmbeddingModel | None" = None
    _lock = threading.Lock()

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or settings.embedding_model
        self._model = None

    # ------------------------------------------------------------------ #
    @classmethod
    def instance(cls) -> "EmbeddingModel":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    # ------------------------------------------------------------------ #
    @property
    def model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    try:
                        from sentence_transformers import SentenceTransformer

                        logger.info("Loading embedding model '%s' ...", self.model_name)
                        self._model = SentenceTransformer(self.model_name)
                        logger.info("Embedding model loaded.")
                    except Exception as exc:  # pragma: no cover - env dependent
                        raise EmbeddingError(
                            "Failed to load the embedding model. Make sure "
                            "sentence-transformers is installed and the model "
                            f"'{self.model_name}' is downloadable.",
                            context={"error": str(exc)},
                        ) from exc
        return self._model

    # ------------------------------------------------------------------ #
    def warmup(self) -> None:
        """Load the model before the first document-processing request."""
        _ = self.model

    @property
    def dimension(self) -> int:
        model = self.model
        for attr in ("get_embedding_dimension", "get_sentence_embedding_dimension"):
            getter = getattr(model, attr, None)
            if callable(getter):
                try:
                    return int(getter())
                except Exception:  # pragma: no cover
                    continue
        return settings.embedding_dim

    def encode(self, texts: list[str] | str, *, batch_size: int = 32) -> np.ndarray:
        """Return L2-normalised embeddings for the given text(s)."""
        if isinstance(texts, str):
            texts = [texts]
        texts = [t if t and t.strip() else " " for t in texts]
        try:
            started = time.perf_counter()
            vectors = self.model.encode(
                texts,
                batch_size=min(max(batch_size, 1), 64),
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
        except Exception as exc:  # pragma: no cover
            raise EmbeddingError("Failed to compute embeddings", context={"error": str(exc)}) from exc
        logger.info("Embedded %s text chunks in %.2fs", len(texts), time.perf_counter() - started)
        return np.asarray(vectors, dtype="float32")


def get_embedder() -> EmbeddingModel:
    return EmbeddingModel.instance()
