"""Schemas for notes, quizzes, flashcards, visualizations, knowledge graph, syllabus."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

# --------------------------------------------------------------------------- #
# Notes
# --------------------------------------------------------------------------- #
NOTE_TYPES = (
    "chapter", "short", "detailed", "definitions", "key_points",
    "pros_cons", "examples", "exam_answers", "topic_summary",
)


class NoteRequest(BaseModel):
    document_ids: list[int] = Field(default_factory=list)
    note_type: str = Field(default="chapter")
    style: str = Field(default="medium", pattern="^(simple|medium|detailed)$")
    topic: str | None = Field(default=None, max_length=255)


class NoteSection(BaseModel):
    heading: str
    content: str
    page_references: list[int] = Field(default_factory=list)


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int | None = None
    note_type: str
    style: str
    topic: str | None = None
    title: str
    content: str
    sections: list[dict] = Field(default_factory=list)
    page_references: list[int] = Field(default_factory=list)
    created_at: datetime


# --------------------------------------------------------------------------- #
# Quiz
# --------------------------------------------------------------------------- #
class QuizGenerateRequest(BaseModel):
    document_ids: list[int] = Field(default_factory=list)
    num_questions: int = Field(default=10, ge=1, le=50)
    question_types: list[str] = Field(default_factory=lambda: ["mcq"])
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")
    topic: str | None = Field(default=None, max_length=255)
    timer_minutes: int = Field(default=0, ge=0, le=300)
    title: str | None = Field(default=None, max_length=512)


class QuizQuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int
    qtype: str
    topic: str | None = None
    question: str
    options: list[str] = Field(default_factory=list)
    explanation: str = ""
    source_page: int | None = None


class QuizOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    topic: str | None = None
    difficulty: str
    timer_minutes: int
    question_count: int
    question_types: list[str] = Field(default_factory=list)
    document_id: int | None = None
    created_at: datetime
    questions: list[QuizQuestionOut] = Field(default_factory=list)


class QuizListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    topic: str | None = None
    difficulty: str
    question_count: int
    document_id: int | None = None
    created_at: datetime


class QuizAnswerIn(BaseModel):
    question_id: int
    answer: str = ""


class QuizSubmitRequest(BaseModel):
    answers: list[QuizAnswerIn]
    time_taken_seconds: int = Field(default=0, ge=0)


class QuizAnswerResult(BaseModel):
    question_id: int
    question: str
    qtype: str
    topic: str | None = None
    user_answer: str
    correct_answer: str
    is_correct: bool
    explanation: str
    options: list[str] = Field(default_factory=list)
    source_page: int | None = None


class QuizAttemptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    quiz_id: int
    score: float
    total_questions: int
    correct_count: int
    percentage: float
    time_taken_seconds: int
    weak_topics: list[str] = Field(default_factory=list)
    analysis: dict = Field(default_factory=dict)
    created_at: datetime


class QuizResultOut(BaseModel):
    attempt: QuizAttemptOut
    results: list[QuizAnswerResult]


# --------------------------------------------------------------------------- #
# Flashcards
# --------------------------------------------------------------------------- #
class FlashcardGenerateRequest(BaseModel):
    document_ids: list[int] = Field(default_factory=list)
    num_cards: int = Field(default=10, ge=1, le=50)
    topic: str | None = Field(default=None, max_length=255)


class FlashcardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int | None = None
    front: str
    back: str
    keywords: list[str] = Field(default_factory=list)
    topic: str | None = None
    source_page: int | None = None
    status: str
    review_count: int
    last_reviewed_at: datetime | None = None
    created_at: datetime


class FlashcardReviewRequest(BaseModel):
    status: str = Field(pattern="^(new|learning|learned|difficult)$")


class FlashcardStats(BaseModel):
    total: int = 0
    new: int = 0
    learning: int = 0
    learned: int = 0
    difficult: int = 0


# --------------------------------------------------------------------------- #
# Visualizations
# --------------------------------------------------------------------------- #
VIZ_TYPES = (
    "flowchart", "mindmap", "concept_map", "process",
    "comparison", "hierarchy", "knowledge_graph",
)


class VisualizationRequest(BaseModel):
    document_ids: list[int] = Field(default_factory=list)
    viz_type: str = Field(default="mindmap")
    topic: str | None = Field(default=None, max_length=255)


class VisualizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int | None = None
    viz_type: str
    title: str
    topic: str | None = None
    spec: dict = Field(default_factory=dict)
    created_at: datetime


# --------------------------------------------------------------------------- #
# Knowledge graph
# --------------------------------------------------------------------------- #
class KnowledgeGraphRequest(BaseModel):
    document_ids: list[int] = Field(default_factory=list)
    topic: str | None = Field(default=None, max_length=255)


class KnowledgeGraphOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int | None = None
    title: str
    nodes: list[dict] = Field(default_factory=list)
    edges: list[dict] = Field(default_factory=list)
    summary: str | None = None
    created_at: datetime


# --------------------------------------------------------------------------- #
# Syllabus matching
# --------------------------------------------------------------------------- #
class SyllabusMatchRequest(BaseModel):
    material_document_id: int
    syllabus_document_id: int


class SyllabusTopicResult(BaseModel):
    topic: str
    status: str  # covered | partially_covered | missing
    similarity: float
    matched_pages: list[int] = Field(default_factory=list)
    note: str | None = None


class SyllabusAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    material_document_id: int
    syllabus_document_id: int
    coverage_percentage: float
    result: dict = Field(default_factory=dict)
    suggestions: list[str] = Field(default_factory=list)
    created_at: datetime
