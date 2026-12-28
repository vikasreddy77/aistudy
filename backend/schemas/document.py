"""Schemas for documents and extracted content."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DocumentBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DocumentOut(DocumentBase):
    id: int
    original_filename: str
    title: str | None = None
    doc_kind: str = "material"
    file_size: int = 0
    status: str
    stage: str
    progress: int
    error_message: str | None = None
    page_count: int = 0
    char_count: int = 0
    chunk_count: int = 0
    scanned_page_count: int = 0
    ocr_page_count: int = 0
    extraction_method: str | None = None
    is_fully_embedded: bool = False
    created_at: datetime
    updated_at: datetime


class DocumentPageOut(DocumentBase):
    page_number: int
    text: str
    char_count: int
    is_scanned: bool
    ocr_used: bool


class DocumentDetailOut(DocumentOut):
    pages: list[DocumentPageOut] = Field(default_factory=list)


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=512)
    doc_kind: str | None = Field(default=None, pattern="^(material|syllabus)$")


class MessageResponse(BaseModel):
    message: str
