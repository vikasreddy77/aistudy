"""Generated study-note model."""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from backend.models.document import Document


class Note(Base, TimestampMixin):
    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    document_id: Mapped[int | None] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=True
    )

    note_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    style: Mapped[str] = mapped_column(String(20), default="medium")
    topic: Mapped[str | None] = mapped_column(String(255), nullable=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)   # markdown
    sections: Mapped[list] = mapped_column(JSON, default=list)  # structured blocks
    page_references: Mapped[list] = mapped_column(JSON, default=list)

    document: Mapped["Document"] = relationship()
