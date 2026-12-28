"""PDF text extraction with page-level tracking and OCR fallback.

Uses PyMuPDF for fast native text extraction. Pages that appear to be scanned
images (or contain almost no selectable text) are rendered to an image and run
through Tesseract OCR.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from backend.config import settings
from backend.utils.errors import PDFProcessingError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)

ProgressCallback = Callable[[str, int], None]

_WS_RE = re.compile(r"[ \t\u00a0]+")
_MULTI_NL_RE = re.compile(r"\n{3,}")
_HYPHEN_BREAK_RE = re.compile(r"(\w)-\n(\w)")


@dataclass
class ExtractedPage:
    page_number: int
    text: str
    char_count: int
    is_scanned: bool
    ocr_used: bool


@dataclass
class ExtractionResult:
    page_count: int
    pages: list[ExtractedPage] = field(default_factory=list)
    char_count: int = 0
    scanned_page_count: int = 0
    ocr_page_count: int = 0
    method: str = "native"
    warnings: list[str] = field(default_factory=list)

    @property
    def total_chars(self) -> int:
        return sum(p.char_count for p in self.pages)

    @property
    def has_text(self) -> bool:
        return self.total_chars > 0


def clean_text(raw: str) -> str:
    """Normalise whitespace while preserving paragraph breaks and layout intent."""
    if not raw:
        return ""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = _HYPHEN_BREAK_RE.sub(r"\1\2", text)      # de-hyphenate line wraps
    text = _WS_RE.sub(" ", text)                    # collapse runs of spaces
    text = "\n".join(line.strip() for line in text.split("\n"))
    text = _MULTI_NL_RE.sub("\n\n", text)           # collapse blank lines
    return text.strip()


def _ocr_page(page, dpi: int) -> str:
    """Render a PDF page to an image and OCR it with Tesseract."""
    try:
        import pytesseract
        from PIL import Image
    except ImportError as exc:  # pragma: no cover
        raise PDFProcessingError(
            "OCR dependencies are not installed (pytesseract / pillow)."
        ) from exc

    pix = page.get_pixmap(dpi=dpi, alpha=False)
    image = Image.open(io.BytesIO(pix.tobytes("png")))
    try:
        return pytesseract.image_to_string(image, lang=settings.ocr_language)
    except pytesseract.TesseractNotFoundError as exc:
        raise PDFProcessingError(
            "Tesseract is not installed or not on PATH. Install it to OCR scanned PDFs."
        ) from exc
    except pytesseract.TesseractError as exc:
        logger.warning("Tesseract failed on page: %s", exc)
        return ""


def extract_pdf(
    file_path: str | Path,
    progress_cb: ProgressCallback | None = None,
) -> ExtractionResult:
    """Extract text from every page of a PDF.

    Raises :class:`PDFProcessingError` when the file cannot be opened or when
    no text at all could be recovered.
    """
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:  # pragma: no cover
        raise PDFProcessingError("PyMuPDF is not installed.") from exc

    path = Path(file_path)
    if not path.exists():
        raise PDFProcessingError(f"File not found: {path.name}")

    try:
        doc = fitz.open(path)
    except Exception as exc:
        raise PDFProcessingError(f"Could not open PDF: {exc}") from exc

    try:
        if doc.is_encrypted and not doc.authenticate(""):
            raise PDFProcessingError("PDF is password protected and cannot be read.")

        declared_pages = doc.page_count
        if declared_pages == 0:
            raise PDFProcessingError("PDF contains no pages.")

        page_limit = min(declared_pages, settings.max_pdf_pages)
        result = ExtractionResult(page_count=declared_pages)
        if declared_pages > page_limit:
            result.warnings.append(
                f"Document has {declared_pages} pages; only the first {page_limit} were processed."
            )

        ocr_budget = settings.ocr_max_pages
        native_chars = 0
        ocr_chars = 0

        for index in range(page_limit):
            page = doc.load_page(index)
            page_number = index + 1
            raw = page.get_text("text") or ""
            text = clean_text(raw)

            is_scanned = len(text) < settings.min_page_chars
            ocr_used = False

            if is_scanned and settings.ocr_enabled and ocr_budget > 0:
                if progress_cb:
                    progress_cb(f"OCR page {page_number}/{page_limit}", 5 + int(85 * index / page_limit))
                ocr_text = clean_text(_ocr_page(page, settings.ocr_dpi))
                ocr_budget -= 1
                if len(ocr_text) >= settings.min_page_chars:
                    text = ocr_text
                    ocr_used = True
                    ocr_chars += len(text)
                elif len(ocr_text) > len(text):
                    text = ocr_text
                    ocr_used = True
            elif is_scanned and settings.ocr_enabled and ocr_budget <= 0:
                result.warnings.append(
                    f"OCR budget exhausted; page {page_number} left as-is."
                )

            if not ocr_used:
                native_chars += len(text)

            result.pages.append(
                ExtractedPage(
                    page_number=page_number,
                    text=text,
                    char_count=len(text),
                    is_scanned=is_scanned,
                    ocr_used=ocr_used,
                )
            )

            if progress_cb and index % 5 == 0:
                progress_cb(f"Extracting text ({page_number}/{page_limit})", 5 + int(85 * index / page_limit))

        if not result.has_text:
            raise PDFProcessingError(
                "No readable text could be extracted. The PDF may be empty, "
                "corrupted, or contain only unsupported images."
            )

        result.char_count = result.total_chars
        result.scanned_page_count = sum(1 for p in result.pages if p.is_scanned)
        result.ocr_page_count = sum(1 for p in result.pages if p.ocr_used)
        result.method = "ocr" if ocr_chars > native_chars else ("mixed" if ocr_chars else "native")

        if progress_cb:
            progress_cb("Text extraction complete", 92)
        logger.info(
            "Extracted %s pages (%s chars, method=%s, ocr_pages=%s)",
            len(result.pages), result.char_count, result.method, result.ocr_page_count,
        )
        return result
    finally:
        doc.close()
