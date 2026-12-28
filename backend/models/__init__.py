"""ORM model package - importing it registers all tables with the metadata."""
from backend.models.activity import (
    KnowledgeGraph,
    StudyActivity,
    SyllabusAnalysis,
    Visualization,
)
from backend.models.chat import ChatMessage, ChatSession
from backend.models.document import Chunk, Document, DocumentPage, DocumentStatus
from backend.models.flashcard import Flashcard, FlashcardStatus
from backend.models.note import Note
from backend.models.quiz import Quiz, QuizAnswer, QuizAttempt, QuizQuestion
from backend.models.user import User

__all__ = [
    "User",
    "Document",
    "DocumentPage",
    "Chunk",
    "DocumentStatus",
    "ChatSession",
    "ChatMessage",
    "Note",
    "Quiz",
    "QuizQuestion",
    "QuizAttempt",
    "QuizAnswer",
    "Flashcard",
    "FlashcardStatus",
    "StudyActivity",
    "SyllabusAnalysis",
    "Visualization",
    "KnowledgeGraph",
]
