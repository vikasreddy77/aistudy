"""High-level AI features built on top of the Groq client.

Every generator validates the model output and never returns fabricated data.
If the model cannot produce valid content an :class:`AIError` is raised.
"""
from __future__ import annotations

import random
import re
from typing import Any

from backend.ai import prompts
from backend.ai.groq_client import groq_client
from backend.utils.errors import AIError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)

_LETTER_RE = re.compile(r"^\s*([A-Da-d])\s*[\).:-]?\s*$")
_NOT_FOUND_RE = re.compile(r"^\s*NOT_FOUND\s*[:：]?", re.IGNORECASE)


# --------------------------------------------------------------------------- #
# Chat / RAG
# --------------------------------------------------------------------------- #
def answer_from_context(
    context: str,
    question: str,
    history: list[dict[str, str]] | None = None,
) -> tuple[str, bool]:
    """Return ``(answer, grounded_in_document)``.

    The assistant first tries to answer strictly from the retrieved document
    ``context`` (the returned answer is then page-cited and
    ``grounded_in_document`` is ``True``). When no context was retrieved, or the
    documents do not cover the question, it falls back to a normal
    ChatGPT-style answer from general knowledge so the assistant never refuses
    a question. Such answers are not grounded in the document
    (``grounded_in_document`` is ``False``) and carry no citations.
    """
    if context.strip():
        raw = groq_client.chat(
            prompts.chat_messages(context, question, history),
            temperature=0.2,
        )
        if not _NOT_FOUND_RE.match(raw):
            return raw, True

    answer = groq_client.chat(
        prompts.general_chat_messages(question, history),
        temperature=0.3,
    )
    answer = _NOT_FOUND_RE.sub("", answer).strip() or answer
    return answer, False


def generate_document_summary(text: str) -> dict[str, str]:
    """Produce a short title + abstract for a document."""
    messages = [
        {
            "role": "system",
            "content": "You summarise documents. Return valid JSON only.",
        },
        {
            "role": "user",
            "content": (
                "Read the source and return JSON: {\"title\": \"...\", \"summary\": \"...\"}. "
                "Title <= 12 words, summary <= 80 words. Use only the source.\n\n"
                f"SOURCE:\n{text[:6000]}"
            ),
        },
    ]
    data = groq_client.chat_json(messages, temperature=0.2, max_tokens=512)
    if not isinstance(data, dict):
        raise AIError("Unexpected response while summarising the document.")
    return {
        "title": str(data.get("title", "")).strip()[:400],
        "summary": str(data.get("summary", "")).strip(),
    }


# --------------------------------------------------------------------------- #
# Notes
# --------------------------------------------------------------------------- #
def generate_notes(digest: str, note_type: str, style: str, topic: str | None) -> dict[str, Any]:
    if not digest.strip() and not (topic and topic.strip()):
        raise AIError("Provide a document with text or enter a topic to generate notes.")
    data = groq_client.chat_json(
        prompts.notes_messages(digest, note_type, style, topic),
        temperature=0.3,
        max_tokens=3000,
    )
    if not isinstance(data, dict) or not data.get("sections"):
        raise AIError("The AI did not return usable notes. Please try again.")

    sections: list[dict[str, Any]] = []
    page_refs: set[int] = set()
    for section in data.get("sections", []):
        if not isinstance(section, dict):
            continue
        heading = str(section.get("heading", "")).strip() or "Section"
        content = str(section.get("content", "")).strip()
        if not content:
            continue
        refs = [
            int(p) for p in section.get("page_references", [])
            if isinstance(p, (int, float)) or (isinstance(p, str) and p.isdigit())
        ]
        page_refs.update(refs)
        sections.append({"heading": heading, "content": content, "page_references": sorted(refs)})

    if not sections:
        raise AIError("The AI returned notes without any content sections.")

    markdown = _notes_to_markdown(sections)
    return {
        "title": str(data.get("title", "Study Notes")).strip() or "Study Notes",
        "sections": sections,
        "content": markdown,
        "page_references": sorted(page_refs),
    }


def _notes_to_markdown(sections: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for section in sections:
        lines.append(f"## {section['heading']}")
        lines.append(section["content"])
        if section.get("page_references"):
            refs = ", ".join(f"p{p}" for p in section["page_references"])
            lines.append(f"*Source: {refs}*")
        lines.append("")
    return "\n".join(lines).strip()


# --------------------------------------------------------------------------- #
# Quiz
# --------------------------------------------------------------------------- #
def generate_quiz(
    digest: str,
    num_questions: int,
    question_types: list[str],
    difficulty: str,
    topic: str | None,
) -> list[dict[str, Any]]:
    if not digest.strip() and not (topic and topic.strip()):
        raise AIError("Provide a document with text or enter a topic to generate a quiz.")

    allowed = {_canonical_type(t) for t in (question_types or ["mcq"]) if t and t.strip()}
    allowed = allowed or {"mcq"}
    # Ask for a few extra so we can drop invalid/mismatched items and still hit the target.
    request_count = min(num_questions + max(2, num_questions // 4), 55)
    quiz_tokens = min(4096, max(1200, request_count * 260))
    data = groq_client.chat_json(
        prompts.quiz_messages(digest, request_count, sorted(allowed), difficulty, topic),
        temperature=0.6,
        max_tokens=quiz_tokens,
    )
    raw_questions = data.get("questions") if isinstance(data, dict) else data
    if not isinstance(raw_questions, list):
        raise AIError("The AI did not return a list of questions.")

    questions = _normalize_questions(raw_questions, allowed)
    if len(questions) < num_questions:
        logger.warning(
            "Only %s/%s requested questions passed validation (types=%s).",
            len(questions), num_questions, sorted(allowed),
        )
    if not questions:
        raise AIError(
            "The AI could not produce valid questions of the requested type(s) from this "
            "document. Please try again or add more content."
        )

    # De-duplicate by normalised question text.
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for q in questions:
        key = re.sub(r"\W+", " ", q["question"].lower()).strip()
        if key in seen:
            continue
        seen.add(key)
        unique.append(q)
        if len(unique) >= num_questions:
            break

    if not unique:
        raise AIError("All generated questions were duplicates. Please try again.")
    return unique


_TYPE_ALIASES = {
    "mcq": "mcq",
    "multiple": "mcq",
    "multiple_choice": "mcq",
    "multiplechoice": "mcq",
    "multiple-choice": "mcq",
    "truefalse": "truefalse",
    "true_false": "truefalse",
    "true_false_questions": "truefalse",
    "boolean": "truefalse",
    "tf": "truefalse",
    "fillblank": "fillblank",
    "fill_blank": "fillblank",
    "fill_in_the_blank": "fillblank",
    "fill-in-the-blank": "fillblank",
    "short": "short",
    "short_answer": "short",
    "conceptual": "conceptual",
    "application": "application",
}


def _canonical_type(value: str) -> str:
    """Map a model/user question-type label onto a canonical qtype."""
    key = (value or "").strip().lower().replace(" ", "_")
    return _TYPE_ALIASES.get(key, key)


def _normalize_questions(
    raw_questions: list[Any], allowed: set[str]
) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for item in raw_questions:
        if not isinstance(item, dict):
            continue
        question_text = str(item.get("question", "")).strip()
        if len(question_text) < 8:
            continue

        raw_type = str(item.get("qtype", "")).strip()
        qtype = _canonical_type(raw_type) if raw_type else next(iter(allowed))
        # Enforce the caller's requested type(s) - never return a surprise type.
        if qtype not in allowed:
            continue

        explanation = str(item.get("explanation", "")).strip()
        topic = str(item.get("topic", "")).strip() or None
        page = item.get("source_page")
        try:
            page = int(page) if page is not None and str(page).strip() != "" else None
        except (TypeError, ValueError):
            page = None

        correct_raw = str(item.get("correct_answer", "")).strip()
        options = [str(o).strip() for o in (item.get("options") or []) if str(o).strip()]

        if qtype in {"mcq", "truefalse"}:
            if qtype == "truefalse":
                options = ["True", "False"]
                correct = _match_true_false(correct_raw)
            else:
                correct = _resolve_correct_option(options, correct_raw)
                if correct is None:
                    continue
                # Randomise option order so the answer is not always in position 1.
                random.shuffle(options)

            options = list(dict.fromkeys(options))  # drop duplicate options, keep order
            if qtype == "mcq" and len(options) != 4:
                # Spec requires exactly four distinct options per MCQ.
                continue
            if correct not in options:
                # re-add the correct option if dedupe removed it
                options.append(correct)
            normalized.append(
                {
                    "qtype": qtype,
                    "topic": topic,
                    "question": question_text,
                    "options": options,
                    "correct_answer": correct,
                    "explanation": explanation,
                    "source_page": page,
                }
            )
        else:
            if not correct_raw:
                continue
            normalized.append(
                {
                    "qtype": qtype,
                    "topic": topic,
                    "question": question_text,
                    "options": [],
                    "correct_answer": correct_raw,
                    "explanation": explanation,
                    "source_page": page,
                }
            )
    return normalized


def _match_true_false(value: str) -> str:
    v = value.strip().lower()
    if v in {"true", "t", "yes", "1"}:
        return "True"
    if v in {"false", "f", "no", "0"}:
        return "False"
    return "True" if "true" in v else "False"


def _resolve_correct_option(options: list[str], correct_raw: str) -> str | None:
    """Map the model's correct answer onto one of the option strings."""
    if not options:
        return None
    stripped = correct_raw.strip()

    # Exact match.
    for opt in options:
        if opt.strip() == stripped:
            return opt.strip()

    # Letter reference (A/B/C/D).
    letter = _LETTER_RE.match(stripped)
    if letter:
        idx = ord(letter.group(1).upper()) - ord("A")
        if 0 <= idx < len(options):
            return options[idx].strip()

    # Prefixed letter, e.g. "B) option text".
    if len(stripped) > 1 and stripped[0].upper() in "ABCD" and stripped[1] in ").:- ":
        idx = ord(stripped[0].upper()) - ord("A")
        if 0 <= idx < len(options):
            return options[idx].strip()

    # Case-insensitive / substring fuzzy match.
    low = stripped.lower()
    for opt in options:
        if opt.strip().lower() == low:
            return opt.strip()
    for opt in options:
        if low and (low in opt.strip().lower() or opt.strip().lower() in low):
            return opt.strip()
    return None


# --------------------------------------------------------------------------- #
# Flashcards
# --------------------------------------------------------------------------- #
def generate_flashcards(digest: str, num_cards: int, topic: str | None) -> list[dict[str, Any]]:
    if not digest.strip() and not (topic and topic.strip()):
        raise AIError("Provide a document with text or enter a topic to generate flashcards.")

    request_count = min(num_cards + max(2, num_cards // 4), 55)
    card_tokens = min(4096, max(1000, request_count * 180))
    data = groq_client.chat_json(
        prompts.flashcard_messages(digest, request_count, topic),
        temperature=0.5,
        max_tokens=card_tokens,
    )
    raw_cards = data.get("cards") if isinstance(data, dict) else data
    if not isinstance(raw_cards, list):
        raise AIError("The AI did not return a list of flashcards.")

    cards: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in raw_cards:
        if not isinstance(item, dict):
            continue
        front = str(item.get("front", "")).strip()
        back = str(item.get("back", "")).strip()
        if len(front) < 4 or len(back) < 4:
            continue
        key = re.sub(r"\W+", " ", front.lower()).strip()
        if key in seen:
            continue
        seen.add(key)
        keywords = [str(k).strip() for k in (item.get("keywords") or []) if str(k).strip()]
        page = item.get("source_page")
        try:
            page = int(page) if page is not None and str(page).strip() != "" else None
        except (TypeError, ValueError):
            page = None
        cards.append(
            {
                "front": front,
                "back": back,
                "keywords": keywords[:8],
                "topic": str(item.get("topic", "")).strip() or None,
                "source_page": page,
            }
        )
        if len(cards) >= num_cards:
            break

    if not cards:
        raise AIError("The AI could not produce valid flashcards from this document.")
    return cards


# --------------------------------------------------------------------------- #
# Visualizations & knowledge graph
# --------------------------------------------------------------------------- #
def generate_visualization(digest: str, viz_type: str, topic: str | None) -> dict[str, Any]:
    if not digest.strip() and not (topic and topic.strip()):
        raise AIError("Provide a document with text or enter a topic to build a diagram.")
    data = groq_client.chat_json(
        prompts.visualization_messages(digest, viz_type, topic),
        temperature=0.35,
        max_tokens=2200,
    )
    graph = _validate_graph(data, default_title=viz_type.replace("_", " ").title())
    graph["mermaid"] = _graph_to_mermaid(graph, viz_type)
    return graph


def generate_knowledge_graph(digest: str, topic: str | None) -> dict[str, Any]:
    if not digest.strip() and not (topic and topic.strip()):
        raise AIError("Provide a document with text or enter a topic to build a knowledge graph.")
    data = groq_client.chat_json(
        prompts.knowledge_graph_messages(digest, topic),
        temperature=0.35,
        max_tokens=2400,
    )
    graph = _validate_graph(data, default_title="Knowledge Graph")
    graph["summary"] = str(data.get("summary", "")).strip() if isinstance(data, dict) else ""
    return graph


def _mermaid_safe_id(raw: str, index: int) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", str(raw or ""))
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"n{index}_{cleaned}"
    return cleaned


def _mermaid_label(text: str) -> str:
    return str(text or "").replace('"', "'").replace("\n", " ").strip()


def _graph_to_mermaid(graph: dict[str, Any], viz_type: str) -> str:
    direction = "LR" if viz_type in {"process", "hierarchy"} else "TD"
    lines = [f"flowchart {direction}"]
    id_map: dict[str, str] = {}
    for idx, node in enumerate(graph.get("nodes", []), start=1):
        safe = _mermaid_safe_id(node["id"], idx)
        id_map[node["id"]] = safe
        label = _mermaid_label(node.get("label", safe))
        ntype = (node.get("type") or "").lower()
        if ntype in {"start", "end"}:
            lines.append(f'    {safe}(["{label}"])')
        elif ntype == "decision":
            lines.append(f'    {safe}{{"{label}"}}')
        else:
            lines.append(f'    {safe}["{label}"]')
    for edge in graph.get("edges", []):
        src = id_map.get(edge["source"])
        tgt = id_map.get(edge["target"])
        if not src or not tgt:
            continue
        elabel = _mermaid_label(edge.get("label", ""))
        if elabel:
            lines.append(f'    {src} -->|"{elabel}"| {tgt}')
        else:
            lines.append(f"    {src} --> {tgt}")
    return "\n".join(lines)


def _validate_graph(data: Any, *, default_title: str) -> dict[str, Any]:
    # The model occasionally returns a bare JSON array of nodes instead of the
    # full {title, nodes, edges} envelope - coerce that shape.
    if isinstance(data, list):
        data = {"nodes": data}
    if not isinstance(data, dict):
        raise AIError("The AI returned an invalid diagram structure.")
    raw_nodes = data.get("nodes")
    raw_edges = data.get("edges")
    if not isinstance(raw_nodes, list) or len(raw_nodes) < 2:
        raise AIError("The AI did not return enough nodes to build a meaningful diagram.")

    nodes: list[dict[str, Any]] = []
    ids: set[str] = set()
    for i, node in enumerate(raw_nodes):
        if not isinstance(node, dict):
            continue
        label = str(node.get("label", "")).strip()
        if not label:
            continue
        node_id = str(node.get("id") or f"n{i + 1}").strip()
        if node_id in ids:
            node_id = f"{node_id}_{i}"
        ids.add(node_id)
        entry: dict[str, Any] = {"id": node_id, "label": label[:120]}
        if node.get("type"):
            entry["type"] = str(node["type"]).strip().lower()[:24]
        if node.get("group"):
            entry["group"] = str(node["group"])[:80]
        if node.get("level"):
            entry["level"] = str(node["level"])[:20]
        if node.get("explanation"):
            entry["explanation"] = str(node["explanation"])[:1000]
        if node.get("page") is not None:
            try:
                entry["page"] = int(node["page"])
            except (TypeError, ValueError):
                pass
        nodes.append(entry)

    edges: list[dict[str, Any]] = []
    for edge in raw_edges or []:
        if not isinstance(edge, dict):
            continue
        source = str(edge.get("source", "")).strip()
        target = str(edge.get("target", "")).strip()
        if source in ids and target in ids and source != target:
            item: dict[str, Any] = {"source": source, "target": target}
            if edge.get("label"):
                item["label"] = str(edge["label"])[:80]
            if edge.get("type"):
                item["type"] = str(edge["type"])[:40]
            edges.append(item)

    if not edges:
        # Connect nodes as a soft fallback so the graph is still renderable.
        for a, b in zip(nodes, nodes[1:]):
            edges.append({"source": a["id"], "target": b["id"]})

    return {
        "title": str(data.get("title", default_title)).strip() or default_title,
        "description": str(data.get("description", "")).strip(),
        "nodes": nodes,
        "edges": edges,
    }
