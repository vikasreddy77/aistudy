"""Document upload, status, listing, preview and deletion routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.document import DocumentPage
from backend.models.user import User
from backend.schemas.document import (
    DocumentDetailOut,
    DocumentOut,
    DocumentUpdate,
    MessageResponse,
)
from backend.services import document_service
from backend.rag.retriever import get_document_digest
from backend.ai.ai_service import generate_document_summary
from backend.utils.errors import ValidationError
from backend.utils.security import get_current_user

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(...),
    doc_kind: str = Form("material"),
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> DocumentOut:
    """Upload a PDF and kick off asynchronous extraction + indexing."""
    document = document_service.validate_and_save_upload(file, current.id, db, doc_kind=doc_kind)
    document_service.start_processing(document.id)
    return DocumentOut.model_validate(document)


@router.post("/{document_id}/summary")
def summarize_document(
    document_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> dict[str, str]:
    """Generate an on-demand summary from a ready, user-owned document."""
    document = document_service.get_document(db, document_id, current.id)
    if document.status != "ready":
        raise ValidationError(
            f"Document is not ready yet (status: {document.status}, stage: {document.stage})."
        )
    digest = get_document_digest(db, [document_id], max_chars=12000, strategy="spread")
    if not digest.strip():
        raise ValidationError("No extracted text is available for this document.")
    result = generate_document_summary(digest)
    if not result.get("summary"):
        raise ValidationError("The AI returned an empty summary. Please try again.")
    return result


@router.get("", response_model=list[DocumentOut])
def list_documents(
    doc_kind: str | None = Query(default=None, pattern="^(material|syllabus)$"),
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> list[DocumentOut]:
    documents = document_service.list_documents(db, current.id, doc_kind=doc_kind)
    return [DocumentOut.model_validate(d) for d in documents]


@router.get("/{document_id}", response_model=DocumentDetailOut)
def get_document(
    document_id: int,
    include_pages: bool = Query(default=True),
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> DocumentDetailOut:
    document = document_service.get_document(db, document_id, current.id)
    page_rows = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_id == document.id)
        .order_by(DocumentPage.page_number)
        .all()
        if include_pages
        else []
    )
    pages = [
        {
            "page_number": p.page_number,
            "text": p.text,
            "char_count": p.char_count,
            "is_scanned": p.is_scanned,
            "ocr_used": p.ocr_used,
        }
        for p in page_rows
    ]
    base = DocumentOut.model_validate(document)
    return DocumentDetailOut(**base.model_dump(), pages=pages)


@router.get("/{document_id}/status", response_model=DocumentOut)
def get_status(
    document_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> DocumentOut:
    """Lightweight polling endpoint used by the upload progress UI."""
    document = document_service.get_document(db, document_id, current.id)
    return DocumentOut.model_validate(document)


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(
    document_id: int,
    payload: DocumentUpdate,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> DocumentOut:
    document = document_service.get_document(db, document_id, current.id)
    if payload.title is not None:
        document.title = payload.title
    if payload.doc_kind is not None:
        document.doc_kind = payload.doc_kind
    db.commit()
    db.refresh(document)
    return DocumentOut.model_validate(document)


@router.post("/{document_id}/reprocess", response_model=DocumentOut)
def reprocess_document(
    document_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> DocumentOut:
    document = document_service.get_document(db, document_id, current.id)
    document.status = "pending"
    document.stage = "queued"
    document.progress = 0
    document.error_message = None
    db.commit()
    document_service.start_processing(document.id)
    return DocumentOut.model_validate(document)


@router.delete("/{document_id}", response_model=MessageResponse)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> MessageResponse:
    document_service.delete_document(db, document_id, current.id)
    return MessageResponse(message="Document deleted.")
