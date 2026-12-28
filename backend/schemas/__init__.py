"""Pydantic request/response schemas."""
from backend.schemas.chat import (
    ChatAskRequest,
    ChatMessageOut,
    ChatResponse,
    ChatSessionDetailOut,
    ChatSessionOut,
    Citation,
)
from backend.schemas.dashboard import (
    ActivityOut,
    DashboardOut,
    DashboardStats,
    ScorePoint,
    WeakTopic,
)
from backend.schemas.document import (
    DocumentDetailOut,
    DocumentOut,
    DocumentPageOut,
    DocumentUpdate,
    MessageResponse,
)
from backend.schemas.study import (
    FlashcardGenerateRequest,
    FlashcardOut,
    FlashcardReviewRequest,
    FlashcardStats,
    KnowledgeGraphOut,
    KnowledgeGraphRequest,
    NoteOut,
    NoteRequest,
    NoteSection,
    QuizAnswerIn,
    QuizAnswerResult,
    QuizAttemptOut,
    QuizGenerateRequest,
    QuizListItem,
    QuizOut,
    QuizQuestionOut,
    QuizResultOut,
    QuizSubmitRequest,
    SyllabusAnalysisOut,
    SyllabusMatchRequest,
    SyllabusTopicResult,
    VisualizationOut,
    VisualizationRequest,
)
from backend.schemas.user import Token, UserCreate, UserLogin, UserOut, UserUpdate

__all__ = [
    "UserCreate", "UserLogin", "UserOut", "UserUpdate", "Token",
    "DocumentOut", "DocumentDetailOut", "DocumentPageOut", "DocumentUpdate", "MessageResponse",
    "ChatAskRequest", "ChatResponse", "ChatMessageOut", "ChatSessionOut",
    "ChatSessionDetailOut", "Citation",
    "NoteRequest", "NoteOut", "NoteSection",
    "QuizGenerateRequest", "QuizOut", "QuizQuestionOut", "QuizListItem",
    "QuizSubmitRequest", "QuizAnswerIn", "QuizAnswerResult", "QuizAttemptOut", "QuizResultOut",
    "FlashcardGenerateRequest", "FlashcardOut", "FlashcardReviewRequest", "FlashcardStats",
    "VisualizationRequest", "VisualizationOut",
    "KnowledgeGraphRequest", "KnowledgeGraphOut",
    "SyllabusMatchRequest", "SyllabusAnalysisOut", "SyllabusTopicResult",
    "DashboardOut", "DashboardStats", "WeakTopic", "ScorePoint", "ActivityOut",
]
