"""Entry point for the AI Study Companion Portal.

Run with::

    uvicorn main:app --reload --port 8000

or simply::

    python main.py
"""
from __future__ import annotations

import uvicorn

from backend.app import app  # noqa: F401  (re-exported for `uvicorn main:app`)
from backend.config import settings

if __name__ == "__main__":
    uvicorn.run(
        "backend.app:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level="info",
    )
