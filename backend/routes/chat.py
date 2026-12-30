"""RAG chat routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.user import User
from backend.schemas.chat import (
    ChatAskRequest,
    ChatResponse,
    ChatSessionDetailOut,
    ChatSessionOut,
    Citation,
)
from backend.schemas.document import MessageResponse
from backend.services import chat_service
from backend.utils.security import get_current_user

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/ask", response_model=ChatResponse)
def ask(
    payload: ChatAskRequest,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> ChatResponse:
    result = chat_service.ask(
        db,
        current.id,
        payload.question,
        payload.document_ids,
        session_id=payload.session_id,
        top_k=payload.top_k,
    )
    return ChatResponse(
        session_id=result["session_id"],
        answer=result["answer"],
        citations=[Citation(**c) for c in result["citations"]],
        found_in_document=result["found_in_document"],
        message=result["message"],
    )


@router.get("/sessions", response_model=list[ChatSessionOut])
def list_sessions(
    db: Session = Depends(get_db), current: User = Depends(get_current_user)
) -> list[ChatSessionOut]:
    return [ChatSessionOut.model_validate(s) for s in chat_service.list_sessions(db, current.id)]


@router.get("/sessions/{session_id}", response_model=ChatSessionDetailOut)
def get_session(
    session_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> ChatSessionDetailOut:
    session = chat_service.get_session(db, session_id, current.id)
    return ChatSessionDetailOut.model_validate(session)


@router.delete("/sessions/{session_id}", response_model=MessageResponse)
def delete_session(
    session_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> MessageResponse:
    chat_service.delete_session(db, session_id, current.id)
    return MessageResponse(message="Chat session deleted.")


@router.post("/ask-with-attachments", response_model=ChatResponse)
async def ask_with_attachments(
    question: str = Form(""),
    document_ids: list[int] = Form(default=[]),
    session_id: int | None = Form(default=None),
    top_k: int | None = Form(default=None),
    files: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
) -> ChatResponse:
    """Answer using temporary chat attachments without creating My Documents rows."""
    import io
    import zipfile
    import xml.etree.ElementTree as ET
    from pathlib import Path

    from fastapi import HTTPException

    parts: list[str] = []
    for upload in files:
        name = (upload.filename or "attachment").strip()
        raw = await upload.read(10 * 1024 * 1024 + 1)
        if len(raw) > 10 * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"{name} exceeds the 10 MB chat attachment limit.")
        ext = Path(name).suffix.lower()
        extracted = ""
        try:
            if ext == ".pdf":
                import fitz
                with fitz.open(stream=raw, filetype="pdf") as pdf:
                    extracted = "\\n".join(page.get_text() for page in pdf)[:12000]
            elif ext in {".txt", ".md", ".csv", ".json"}:
                extracted = raw.decode("utf-8-sig", errors="replace")[:12000]
            elif ext == ".docx":
                with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                    xml = ET.fromstring(archive.read("word/document.xml"))
                extracted = " ".join(node.text or "" for node in xml.iter() if node.tag.endswith("}t"))[:12000]
            elif ext in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
                from PIL import Image
                import pytesseract
                image = Image.open(io.BytesIO(raw)).convert("RGB")
                image.thumbnail((1800, 1800))
                extracted = pytesseract.image_to_string(image)[:12000]
            else:
                raise HTTPException(status_code=415, detail=f"Unsupported chat attachment: {name}")
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Could not read {name}: {str(exc)[:200]}") from exc
        if not extracted.strip():
            extracted = "[No readable text was extracted from this file.]"
        parts.append(f"ATTACHMENT: {name}\\n{extracted}")

    combined = (question or "").strip()
    if parts:
        combined += "\\n\\nUse the following temporary chat attachment content to answer. These files are not saved to My Documents:\\n\\n" + "\\n\\n".join(parts)
    if not combined.strip():
        raise HTTPException(status_code=422, detail="Enter a question or attach a readable file.")
    result = chat_service.ask(db, current.id, combined[:30000], document_ids, session_id=session_id, top_k=top_k)
    return ChatResponse(
        session_id=result["session_id"], answer=result["answer"],
        citations=[Citation(**c) for c in result["citations"]],
        found_in_document=result["found_in_document"], message=result["message"],
    )
