"""Low-memory deterministic text embeddings.

This implementation intentionally avoids PyTorch / Transformers because the
Render free instance has a 512 MiB memory limit. It uses signed feature hashing
over words and character n-grams, producing stable 384-dimensional vectors
without downloading or loading a neural model.
"""
from __future__ import annotations

import hashlib
import re
import time

import numpy as np

from backend.config import settings
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)


class EmbeddingError(RuntimeError):
    pass


class EmbeddingModel:
    """Small deterministic feature-hashing encoder compatible with Chroma."""

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = "feature-hashing-384"
        self._dimension = int(settings.embedding_dim or 384)

    @classmethod
    def instance(cls) -> "EmbeddingModel":
        if not hasattr(cls, "_singleton"):
            cls._singleton = cls()
        return cls._singleton

    @property
    def model(self):
        return self

    def warmup(self) -> None:
        return None

    @property
    def dimension(self) -> int:
        return self._dimension

    def _encode_one(self, text: str) -> np.ndarray:
        vector = np.zeros(self._dimension, dtype="float32")
        lowered = (text or "").lower()
        words = _TOKEN_RE.findall(lowered)
        features = list(words)
        # Character n-grams help match related word forms without a model.
        compact = " ".join(words)
        for token in words:
            padded = f"^{token}$"
            features.extend(padded[i:i+n] for n in (3, 4, 5) for i in range(max(0, len(padded)-n+1)))
        for feature in features:
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            number = int.from_bytes(digest, "little")
            index = number % self._dimension
            vector[index] += 1.0 if (number >> 8) & 1 else -1.0
        norm = float(np.linalg.norm(vector))
        if norm:
            vector /= norm
        return vector

    def encode(self, texts: list[str] | str, *, batch_size: int = 8) -> np.ndarray:
        if isinstance(texts, str):
            texts = [texts]
        started = time.perf_counter()
        vectors = np.vstack([self._encode_one(t) for t in texts]) if texts else np.empty((0, self._dimension), dtype="float32")
        logger.info("Created %s lightweight embeddings in %.3fs", len(texts), time.perf_counter() - started)
        return vectors


def get_embedder() -> EmbeddingModel:
    return EmbeddingModel.instance()
