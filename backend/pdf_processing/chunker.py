"""Split extracted pages into overlapping, sentence-aware chunks."""
from __future__ import annotations

import re
from dataclasses import dataclass

from backend.config import settings
from backend.pdf_processing.extractor import ExtractedPage

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?。！？])\s+|\n{2,}")


@dataclass
class TextChunk:
    chunk_index: int
    page_number: int
    page_end: int
    text: str
    char_count: int


def _split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(text) if p and p.strip()]
    return parts or [text.strip()]


def _chunk_page(page: ExtractedPage, start_index: int) -> list[TextChunk]:
    """Chunk a single page, keeping every chunk attributed to that page."""
    text = page.text.strip()
    chunks: list[TextChunk] = []
    if not text:
        return chunks

    size = settings.chunk_size
    overlap = settings.chunk_overlap

    if len(text) <= size:
        return [
            TextChunk(start_index, page.page_number, page.page_number, text, len(text))
        ]

    sentences = _split_sentences(text)
    buffer = ""
    idx = start_index

    def flush(buf: str) -> None:
        nonlocal idx
        value = buf.strip()
        if value:
            chunks.append(
                TextChunk(idx, page.page_number, page.page_number, value, len(value))
            )
            idx += 1

    for sentence in sentences:
        if not buffer:
            buffer = sentence
            continue
        if len(buffer) + 1 + len(sentence) <= size:
            buffer = f"{buffer} {sentence}"
        else:
            flush(buffer)
            # carry an overlap tail for context continuity
            tail = buffer[-overlap:] if overlap else ""
            buffer = f"{tail} {sentence}".strip() if tail else sentence

    flush(buffer)
    return chunks


def chunk_pages(pages: list[ExtractedPage]) -> list[TextChunk]:
    """Chunk a full document, preserving page-level provenance."""
    all_chunks: list[TextChunk] = []
    for page in pages:
        page_chunks = _chunk_page(page, len(all_chunks))
        all_chunks.extend(page_chunks)
    # Re-index defensively so indices are contiguous.
    for i, chunk in enumerate(all_chunks):
        chunk.chunk_index = i
    return all_chunks
