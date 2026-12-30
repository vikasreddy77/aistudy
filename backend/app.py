"""FastAPI application factory for the AI Study Companion Portal."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import BASE_DIR, settings
from backend.database.session import init_db
from backend.routes import api_router
from backend.utils.errors import register_exception_handlers
from backend.utils.logging_config import configure_logging, get_logger

configure_logging()
logger = get_logger(__name__)

FRONTEND_DIR = BASE_DIR / "frontend"


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialise the database and log the active configuration on startup."""
    init_db()
    # Warm up ChromaDB once on the main thread.  Creating the persistent
    # client is not safe to do concurrently from multiple worker threads,
    # so we pay that cost here before any uploads are processed.
    try:
        from backend.rag.vector_store import get_vector_store

        get_vector_store().warmup()
        logger.info("Vector store ready at %s", settings.chroma_dir)
    except Exception as exc:  # pragma: no cover - non-fatal at boot
        logger.error("Could not warm up the vector store: %s", exc)

    # Resume persisted uploads interrupted by a previous instance restart.
    try:
        from backend.services.document_service import recover_interrupted_documents
        recover_interrupted_documents()
    except Exception:
        logger.exception("Could not recover interrupted PDF processing jobs")

    logger.info("=" * 68)
    logger.info("%s is starting up", settings.app_name)
    logger.info("AI enabled : %s", settings.ai_enabled)
    if settings.ai_enabled:
        logger.info("Groq model : %s", settings.groq_model)
    else:
        logger.warning(
            "GROQ_API_KEY is not set - AI features will return a clear "
            "'not configured' error until a key is provided in .env"
        )
    logger.info("Embeddings : %s", settings.embedding_model)
    logger.info("=" * 68)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "A fully functional AI Study Companion: upload PDFs, chat with them (RAG), "
            "and generate notes, quizzes, flashcards, diagrams and knowledge graphs."
        ),
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "https://vikasreddy77.github.io",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )

    register_exception_handlers(app)

    @app.get("/api/health", tags=["system"])
    def health() -> dict:
        return {"status": "ok", "app": settings.app_name, "ai_enabled": settings.ai_enabled}

    @app.get("/api/system/status", tags=["system"])
    def system_status() -> dict:
        """Public runtime configuration the frontend uses to adapt its UI.

        Never exposes secrets - only whether the AI key is present and the
        operational limits the client needs to validate uploads locally.
        """
        return {
            "app_name": settings.app_name,
            "ai_enabled": settings.ai_enabled,
            "groq_model": settings.groq_model if settings.ai_enabled else None,
            "embedding_model": settings.embedding_model,
            "max_upload_mb": settings.max_upload_mb,
            "allowed_extensions": list(settings.allowed_extensions),
            "ocr_enabled": settings.ocr_enabled,
            "google_client_id": settings.google_client_id,
        }

    app.include_router(api_router)

    # ---- static frontend ------------------------------------------------ #
    if FRONTEND_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

        @app.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(str(FRONTEND_DIR / "index.html"))

        @app.get("/favicon.ico", include_in_schema=False)
        def favicon() -> JSONResponse:
            return JSONResponse(content={}, status_code=204)

    return app


app = create_app()
