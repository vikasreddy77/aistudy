"""Aggregate all API routers."""
from fastapi import APIRouter

from backend.routes import (
    auth,
    chat,
    dashboard,
    documents,
    flashcards,
    knowledge_graph,
    notes,
    quiz,
    syllabus,
    visualizations,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(documents.router)
api_router.include_router(chat.router)
api_router.include_router(notes.router)
api_router.include_router(quiz.router)
api_router.include_router(flashcards.router)
api_router.include_router(visualizations.router)
api_router.include_router(knowledge_graph.router)
api_router.include_router(syllabus.router)
api_router.include_router(dashboard.router)

__all__ = ["api_router"]
