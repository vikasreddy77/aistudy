"""Schemas for the dashboard / analytics endpoints."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    activity_type: str
    description: str
    document_id: int | None = None
    meta: dict = Field(default_factory=dict)
    created_at: datetime


class DashboardStats(BaseModel):
    total_documents: int = 0
    ready_documents: int = 0
    total_pages: int = 0
    total_chunks: int = 0
    total_notes: int = 0
    total_quizzes: int = 0
    total_quiz_attempts: int = 0
    average_quiz_score: float = 0.0
    best_quiz_score: float = 0.0
    total_flashcards: int = 0
    learned_flashcards: int = 0
    difficult_flashcards: int = 0
    learning_progress: float = 0.0
    study_streak_days: int = 0
    total_visualizations: int = 0
    total_knowledge_graphs: int = 0
    total_syllabus_analyses: int = 0


class WeakTopic(BaseModel):
    topic: str
    accuracy: float
    attempts: int


class ScorePoint(BaseModel):
    label: str
    value: float


class DashboardOut(BaseModel):
    stats: DashboardStats
    weak_topics: list[WeakTopic] = Field(default_factory=list)
    strong_topics: list[WeakTopic] = Field(default_factory=list)
    recent_activities: list[ActivityOut] = Field(default_factory=list)
    score_history: list[ScorePoint] = Field(default_factory=list)
    documents_by_status: dict[str, int] = Field(default_factory=dict)
