"""Document upload, extraction, chunking and indexing pipeline."""
from __future__ import annotations

import threading
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database.session import SessionLocal
from backend.models.document import Chunk, Document, DocumentPage, DocumentStatus
from backend.pdf_processing.chunker import chunk_pages
from backend.pdf_processing.extractor import extract_pdf
from backend.rag.vector_store import get_vector_store
from backend.services.activity_service import log_activity
from backend.utils.errors import NotFoundError, PDFProcessingError, ValidationError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)

# Prevent duplicate in-process jobs for the same document (e.g. repeated taps).
_processing_lock = threading.Lock()
_processing_ids: set[int] = set()

_PDF_MAGIC = b"%PDF"


# --------------------------------------------------------------------------- #
# Upload
# --------------------------------------------------------------------------- #
def validate_and_save_upload(file: UploadFile, user_id: int, db: Session, *, doc_kind: str = "material") -> Document:
    """Validate an uploaded file, persist it to disk and create a Document row."""
    filename = (file.filename or "").strip()
    if not filename:
        raise ValidationError("No filename provided.")

    extension = Path(filename).suffix.lower()
    if extension not in settings.allowed_extensions:
        raise ValidationError(
            f"Unsupported file type '{extension or 'unknown'}'. Only PDF files are allowed."
        )

    max_bytes = settings.max_upload_mb * 1024 * 1024
    stored_name = f"{uuid.uuid4().hex}{extension}"
    dest = Path(settings.upload_dir) / stored_name
    dest.parent.mkdir(parents=True, exist_ok=True)

    size = 0
    head = b""
    try:
        with dest.open("wb") as out:
            while True:
                chunk = file.file.read(1024 * 1024)
                if not chunk:
                    break
                if not head:
                    head = chunk[:8]
                size += len(chunk)
                if size > max_bytes:
                    raise ValidationError(
                        f"File exceeds the maximum size of {settings.max_upload_mb} MB."
                    )
                out.write(chunk)
    except ValidationError:
        dest.unlink(missing_ok=True)
        raise
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise PDFProcessingError(f"Failed to save the uploaded file: {exc}") from exc

    if size == 0:
        dest.unlink(missing_ok=True)
        raise ValidationError("The uploaded file is empty.")

    if not head.startswith(_PDF_MAGIC):
        dest.unlink(missing_ok=True)
        raise ValidationError("The uploaded file is not a valid PDF (missing %PDF header).")

    document = Document(
        user_id=user_id,
        original_filename=filename,
        stored_filename=stored_name,
        file_path=str(dest),
        file_size=size,
        title=Path(filename).stem,
        doc_kind=doc_kind if doc_kind in {"material", "syllabus"} else "material",
        status=DocumentStatus.PENDING,
        stage="queued",
        progress=0,
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    log_activity(
        db, user_id, "document_uploaded",
        f"Uploaded '{filename}'",
        document_id=document.id,
        meta={"size": size},
    )
    return document


# --------------------------------------------------------------------------- #
# Processing (runs in a background thread with its own DB session)
# --------------------------------------------------------------------------- #
def recover_interrupted_documents() -> int:
    """Resume uploads left pending/processing after an instance restart.

    The PDF and document row are persisted before background work starts, so
    a new instance can safely rerun extraction and upsert vectors.
    """
    db = SessionLocal()
    ids: list[int] = []
    try:
        documents = (
            db.query(Document)
            .filter(Document.status.in_([DocumentStatus.PENDING, DocumentStatus.PROCESSING]))
            .order_by(Document.created_at.asc())
            .all()
        )
        for document in documents:
            if not Path(document.file_path).is_file():
                document.status = DocumentStatus.FAILED
                document.stage = "failed"
                document.error_message = (
                    "The uploaded PDF is missing from server storage. Please upload it again."
                )
                document.is_fully_embedded = False
                continue
            document.status = DocumentStatus.PENDING
            document.stage = "queued"
            document.progress = 0
            document.error_message = None
            ids.append(document.id)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Could not recover interrupted document jobs")
        return 0
    finally:
        db.close()

    for document_id in ids:
        start_processing(document_id)
    if ids:
        logger.info("Resumed %s interrupted document job(s)", len(ids))
    return len(ids)


def start_processing(document_id: int) -> None:
    """Start one processing task per document in this process."""
    with _processing_lock:
        if document_id in _processing_ids:
            logger.info("Skipping duplicate processing request for document %s", document_id)
            return
        _processing_ids.add(document_id)
    thread = threading.Thread(target=_process_document, args=(document_id,), daemon=True, name=f"pdf-{document_id}")
    thread.start()


def _set_progress(db: Session, document: Document, stage: str, progress: int) -> None:
    document.stage = stage
    document.progress = max(0, min(100, progress))
    db.commit()


def _process_document(document_id: int) -> None:
    db = SessionLocal()
    try:
        document = db.get(Document, document_id)
        if document is None:
            logger.error("Document %s vanished before processing.", document_id)
            return

        document.status = DocumentStatus.PROCESSING
        _set_progress(db, document, "starting", 1)

        def on_progress(stage: str, pct: int) -> None:
            _set_progress(db, document, stage, max(2, min(95, pct)))

        # 1. Extract text (with OCR where required).
        result = extract_pdf(document.file_path, progress_cb=on_progress)
        _set_progress(db, document, "saving pages", 94)

        # 2. Persist pages.
        db.query(DocumentPage).filter(DocumentPage.document_id == document_id).delete()
        for page in result.pages:
            db.add(
                DocumentPage(
                    document_id=document_id,
                    page_number=page.page_number,
                    text=page.text,
                    char_count=page.char_count,
                    is_scanned=page.is_scanned,
                    ocr_used=page.ocr_used,
                )
            )
        db.commit()

        # 3. Chunk.
        _set_progress(db, document, "chunking", 95)
        chunks = chunk_pages(result.pages)
        if not chunks:
            raise PDFProcessingError("No chunkable text was produced from this PDF.")

        # 4. Embed + store in the vector database.
        _set_progress(db, document, "embedding", 96)
        store = get_vector_store()
        store.delete_document(document_id)
        payload = [
            {
                "chunk_index": c.chunk_index,
                "page_number": c.page_number,
                "text": c.text,
                "char_count": c.char_count,
            }
            for c in chunks
        ]
        store.add_chunks(document_id, payload)
        _set_progress(db, document, "indexing", 98)

        # 5. Persist chunk metadata.
        db.query(Chunk).filter(Chunk.document_id == document_id).delete()
        for c in chunks:
            db.add(
                Chunk(
                    document_id=document_id,
                    chunk_index=c.chunk_index,
                    page_number=c.page_number,
                    page_end=c.page_end,
                    text=c.text,
                    char_count=c.char_count,
                    vector_id=f"doc{document_id}_chunk{c.chunk_index}",
                )
            )

        document.page_count = result.page_count
        document.processed_pages = len(result.pages)
        document.char_count = result.char_count
        document.chunk_count = len(chunks)
        document.scanned_page_count = result.scanned_page_count
        document.ocr_page_count = result.ocr_page_count
        document.extraction_method = result.method
        document.is_fully_embedded = True
        document.status = DocumentStatus.READY
        document.error_message = None
        _set_progress(db, document, "ready", 100)

        log_activity(
            db, document.user_id, "document_processed",
            f"Processed '{document.original_filename}' ({len(result.pages)} pages, {len(chunks)} chunks)",
            document_id=document_id,
            meta={
                "pages": len(result.pages),
                "chunks": len(chunks),
                "ocr_pages": result.ocr_page_count,
            },
        )
        logger.info("Document %s processed successfully.", document_id)
    except Exception as exc:  # noqa: BLE001 - background worker must not crash
        logger.exception("Processing failed for document %s", document_id)
        try:
            document = db.get(Document, document_id)
            if document is not None:
                document.status = DocumentStatus.FAILED
                document.stage = "failed"
                document.error_message = str(exc)[:2000]
                document.is_fully_embedded = False
                db.commit()
        except Exception:  # pragma: no cover
            db.rollback()
    finally:
        db.close()
        with _processing_lock:
            _processing_ids.discard(document_id)


# --------------------------------------------------------------------------- #
# Retrieval / management helpers
# --------------------------------------------------------------------------- #
def get_document(db: Session, document_id: int, user_id: int) -> Document:
    document = db.get(Document, document_id)
    if document is None or document.user_id != user_id:
        raise NotFoundError(f"Document {document_id} was not found.")
    return document


def list_documents(db: Session, user_id: int, *, doc_kind: str | None = None) -> list[Document]:
    query = db.query(Document).filter(Document.user_id == user_id)
    if doc_kind:
        query = query.filter(Document.doc_kind == doc_kind)
    return query.order_by(Document.created_at.desc()).all()


def delete_document(db: Session, document_id: int, user_id: int) -> None:
    document = get_document(db, document_id, user_id)
    try:
        get_vector_store().delete_document(document_id)
    except Exception as exc:  # pragma: no cover
        logger.warning("Vector cleanup failed for %s: %s", document_id, exc)
    Path(document.file_path).unlink(missing_ok=True)
    db.delete(document)
    db.commit()
    log_activity(db, user_id, "document_deleted", f"Deleted '{document.original_filename}'")


def get_document_ids_for_user(db: Session, user_id: int, document_ids: list[int]) -> list[int]:
    """Filter ``document_ids`` down to those owned by the user and ready."""
    if not document_ids:
        return []
    rows = (
        db.query(Document.id)
        .filter(
            Document.user_id == user_id,
            Document.id.in_(document_ids),
            Document.status == DocumentStatus.READY,
        )
        .all()
    )
    found = {r[0] for r in rows}
    valid = [d for d in document_ids if d in found]
    if not valid:
        raise ValidationError(
            "None of the selected documents are available. They may still be "
            "processing or may have failed.",
        )
    return valid
