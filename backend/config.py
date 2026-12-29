"""Central application configuration.

All secrets (most importantly the Groq API key) are read from environment
variables / a local ``.env`` file and are never exposed to the frontend.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root = .../workspace  (this file lives in workspace/backend/config.py)
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ------------------------------------------------------------------ #
    # Application
    # ------------------------------------------------------------------ #
    app_name: str = "AI Study Companion Portal"
    debug: bool = True
    host: str = "0.0.0.0"
    port: int = 8000

    # ------------------------------------------------------------------ #
    # Security / auth
    # ------------------------------------------------------------------ #
    secret_key: str = Field(default="change-me-in-production-please-set-a-strong-secret")
    algorithm: str = "HS256"
    google_client_id: str | None = None
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days

    # ------------------------------------------------------------------ #
    # Database
    # ------------------------------------------------------------------ #
    database_url: str = f"sqlite:///{BASE_DIR / 'database' / 'study_companion.db'}"

    # ------------------------------------------------------------------ #
    # Storage locations
    # ------------------------------------------------------------------ #
    upload_dir: Path = BASE_DIR / "uploads"
    chroma_dir: Path = BASE_DIR / "chroma_db"

    # ------------------------------------------------------------------ #
    # Upload constraints
    # ------------------------------------------------------------------ #
    max_upload_mb: int = 100
    allowed_extensions: tuple[str, ...] = (".pdf",)

    # ------------------------------------------------------------------ #
    # PDF processing / chunking
    # ------------------------------------------------------------------ #
    chunk_size: int = 1000          # target characters per chunk
    chunk_overlap: int = 150        # overlap between consecutive chunks
    min_page_chars: int = 40        # below this a page is considered empty/scanned
    ocr_enabled: bool = True
    ocr_language: str = "eng"       # tesseract language(s), e.g. "eng+jpn"
    ocr_dpi: int = 200              # render resolution for OCR
    ocr_max_pages: int = 200        # safety cap for OCR work per document
    max_pdf_pages: int = 1000       # hard cap to avoid OOM on huge files

    # ------------------------------------------------------------------ #
    # Embeddings / vector store
    # ------------------------------------------------------------------ #
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384
    chroma_collection: str = "study_documents"
    retrieval_top_k: int = 5
    retrieval_min_score: float = 0.15   # cosine similarity floor

    # ------------------------------------------------------------------ #
    # Groq / LLM
    # ------------------------------------------------------------------ #
    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-20b"
    groq_temperature: float = 0.3
    groq_max_tokens: int = 4096
    groq_timeout_seconds: float = 60.0
    groq_max_retries: int = 3
    groq_retry_backoff_seconds: float = 2.0

    def ensure_directories(self) -> None:
        """Create every directory the application writes to."""
        for path in (self.upload_dir, self.chroma_dir, (BASE_DIR / "database")):
            Path(path).mkdir(parents=True, exist_ok=True)
        Path(self.upload_dir).joinpath(".gitkeep").touch(exist_ok=True)

    @property
    def ai_enabled(self) -> bool:
        """True when a Groq API key has been configured."""
        return bool(self.groq_api_key and self.groq_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings


settings = get_settings()

# Make sure OCR tooling can find the tesseract binary if it lives in a
# non-standard location (harmless if already on PATH).
if os.name != "nt" and "TESSERACT_CMD" in os.environ:
    try:
        import pytesseract

        pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]
    except Exception:  # pragma: no cover - optional
        pass
