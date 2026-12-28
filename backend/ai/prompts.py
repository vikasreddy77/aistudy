"""Prompt templates for every AI feature.

Document-grounded prompts (chat, notes, quiz, flashcards, diagrams) instruct the
model to use only the provided source material. The chat feature additionally
has a general-knowledge prompt so the assistant can still answer questions the
documents do not cover.
"""
from __future__ import annotations

STYLE_GUIDE = {
    "simple": "Use simple, plain English and short sentences. Explain ideas as if to a beginner.",
    "medium": "Use clear academic language with a balanced level of detail.",
    "detailed": "Use thorough, in-depth explanations with technical precision and nuance.",
}

NO_FABRICATION = (
    "You must rely ONLY on the SOURCE MATERIAL provided. "
    "Never invent facts, definitions, page numbers, or citations. "
    "If the source does not contain the answer, say so explicitly."
)

# --------------------------------------------------------------------------- #
# RAG chat
# --------------------------------------------------------------------------- #
CHAT_SYSTEM = (
    "You are an expert study assistant helping a student understand their own "
    "uploaded study material. Answer using ONLY the SOURCE MATERIAL excerpts. "
    "Be accurate, concise and well-structured using clean markdown. When you use "
    "a fact, reference the source page number in the form (page N). "
    "If the student asks for a flowchart, process diagram, mind map, or sequence "
    "diagram of content in the source material, include a valid ```mermaid``` code "
    "block using ONLY facts from the source material (quote node labels containing "
    "special characters like parentheses or brackets). "
    "CRITICAL: If the answer is not contained in the source material, you must "
    "reply starting with 'NOT_FOUND:' followed by a brief, helpful explanation "
    "that the information is not present in the uploaded document(s). Never guess "
    "or use outside knowledge to answer as if it were from the document."
)


def chat_messages(context: str, question: str, history: list[dict[str, str]] | None = None) -> list[dict]:
    messages: list[dict[str, str]] = [{"role": "system", "content": CHAT_SYSTEM}]
    messages.append(
        {
            "role": "system",
            "content": f"SOURCE MATERIAL:\n\n{context}\n\n--- END SOURCE MATERIAL ---",
        }
    )
    for turn in (history or [])[-6:]:
        if turn.get("role") in {"user", "assistant"} and turn.get("content"):
            messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": question})
    return messages


# --------------------------------------------------------------------------- #
# General (document-free) chat - ChatGPT-style fallback
# --------------------------------------------------------------------------- #
GENERAL_CHAT_SYSTEM = (
    "You are a friendly, highly knowledgeable AI study companion — just like ChatGPT. "
    "Answer whatever the student asks, however they phrase it, thoroughly and clearly "
    "from your own knowledge. Adapt depth, tone, and format to what the user wants. "
    "Format responses with clean markdown: short paragraphs, headings, bullet points, "
    "numbered steps, tables, or fenced code blocks where helpful. "
    "IMPORTANT: Whenever the user asks for a flowchart, diagram, architecture, process, "
    "algorithm flow, mind map, sequence diagram, ER diagram, or visual explanation, "
    "always include a valid ```mermaid``` code block (for example `flowchart TD`, "
    "`sequenceDiagram`, `mindmap`, `classDiagram`, or `erDiagram`). Keep node IDs simple "
    "alphanumeric (e.g. A, B, C1), wrap labels with spaces/symbols/parentheses in double "
    "quotes like `A[\"Start Process (Init)\"]`, and never use HTML tags inside Mermaid labels. "
    "Never refuse a reasonable study question and never reply that you cannot help."
)


def general_chat_messages(question: str, history: list[dict[str, str]] | None = None) -> list[dict]:
    messages: list[dict[str, str]] = [{"role": "system", "content": GENERAL_CHAT_SYSTEM}]
    for turn in (history or [])[-6:]:
        if turn.get("role") in {"user", "assistant"} and turn.get("content"):
            messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": question})
    return messages


# --------------------------------------------------------------------------- #
# Notes
# --------------------------------------------------------------------------- #
NOTE_TYPE_GUIDE = {
    "chapter": "Produce complete chapter-wise notes organised by the document's topics/sections.",
    "short": "Produce concise revision notes capturing only the most essential points.",
    "detailed": "Produce exhaustive notes with full explanations, sub-points and context.",
    "definitions": "List every important definition/term with a precise definition from the source.",
    "key_points": "List the key points as crisp bullet points grouped by topic.",
    "pros_cons": "For each major concept, list advantages and disadvantages stated or implied in the source.",
    "examples": "Extract and explain every example present in the source material.",
    "exam_answers": "Write exam-oriented answers: likely questions and model answers grounded in the source.",
    "topic_summary": "Summarise each topic of the document in a few well-structured paragraphs.",
}

NOTES_SYSTEM = (
    "You are an expert academic note-maker. " + NO_FABRICATION +
    " Return valid JSON only."
)


def notes_messages(digest: str, note_type: str, style: str, topic: str | None) -> list[dict]:
    instruction = NOTE_TYPE_GUIDE.get(note_type, NOTE_TYPE_GUIDE["chapter"])
    style_note = STYLE_GUIDE.get(style, STYLE_GUIDE["medium"])
    topic_line = f"Focus specifically on the topic: {topic}." if topic else "Cover the whole document."
    schema = (
        '{\n'
        '  "title": "string",\n'
        '  "sections": [\n'
        '    {"heading": "string", "content": "markdown text", "page_references": [1, 2]}\n'
        '  ]\n'
        '}'
    )
    if digest.strip():
        return [
            {"role": "system", "content": NOTES_SYSTEM},
            {
                "role": "user",
                "content": (
                    f"{instruction}\n{style_note}\n{topic_line}\n\n"
                    f"Return JSON matching exactly this schema:\n{schema}\n\n"
                    f"SOURCE MATERIAL:\n\n{digest}"
                ),
            },
        ]
    return [
        {
            "role": "system",
            "content": (
                "You are an expert academic note-maker. Produce accurate, comprehensive, "
                "well-structured study notes tailored to the user's topic. Return valid JSON only."
            ),
        },
        {
            "role": "user",
            "content": (
                f"{instruction.replace('the document', 'the topic').replace('the source', 'your knowledge')}\n"
                f"{style_note}\nTopic to cover thoroughly: {topic}\n"
                "Use clear markdown (bullet points, bold key terms, tables, formulas, or examples where helpful). "
                "Set page_references to [] since there is no uploaded PDF.\n\n"
                f"Return JSON matching exactly this schema:\n{schema}"
            ),
        },
    ]


# --------------------------------------------------------------------------- #
# Quiz
# --------------------------------------------------------------------------- #
QUIZ_SYSTEM = (
    "You are an expert exam setter. " + NO_FABRICATION +
    " Every question MUST be answerable from the SOURCE MATERIAL. Return valid JSON only."
)

QTYPE_GUIDE = {
    "mcq": "multiple-choice with exactly 4 distinct plausible options and exactly one correct answer",
    "truefalse": 'true/false questions; options must be exactly ["True", "False"]',
    "fillblank": "fill-in-the-blank; the question contains a blank '____' and the correct_answer is the missing word/phrase",
    "short": "short-answer questions with a concise model answer",
    "conceptual": "conceptual 'why/how' questions probing understanding",
    "application": "application-based questions applying a concept to a scenario",
}


def quiz_messages(
    digest: str,
    num_questions: int,
    question_types: list[str],
    difficulty: str,
    topic: str | None,
) -> list[dict]:
    guides = "; ".join(QTYPE_GUIDE.get(t, t) for t in question_types) or QTYPE_GUIDE["mcq"]
    type_list = ", ".join(question_types) if question_types else "mcq"
    topic_line = f"Focus on the topic: {topic}." if topic else "Cover the whole document broadly."
    schema = (
        '{\n'
        '  "questions": [\n'
        '    {\n'
        '      "qtype": "mcq|truefalse|fillblank|short|conceptual|application",\n'
        '      "topic": "short topic label",\n'
        '      "question": "string",\n'
        '      "options": ["opt1", "opt2", "opt3", "opt4"],\n'
        '      "correct_answer": "the exact correct option/value",\n'
        '      "explanation": "why the answer is correct, grounded in the source",\n'
        '      "source_page": 1\n'
        '    }\n'
        '  ]\n'
        '}'
    )
    if digest.strip():
        return [
            {"role": "system", "content": QUIZ_SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Generate exactly {num_questions} UNIQUE questions at {difficulty} difficulty.\n"
                    f"STRICT RULE: every question's \"qtype\" MUST be exactly one of these: [{type_list}]. "
                    f"Do NOT produce any other question type. If [{type_list}] is only 'mcq', every "
                    "single question must be multiple-choice.\n"
                    f"Type requirements: {guides}.\n"
                    f"{topic_line}\n"
                    "Rules:\n"
                    "- For 'mcq', provide exactly 4 distinct, meaningful options with one correct answer.\n"
                    "- Vary the position of the correct answer; do not always put it first.\n"
                    "- Do not repeat or rephrase the same question.\n"
                    "- 'correct_answer' must exactly match one of the options for mcq/truefalse.\n"
                    "- For short/conceptual/application, options may be an empty list.\n\n"
                    f"Return JSON matching exactly this schema:\n{schema}\n\n"
                    f"SOURCE MATERIAL:\n\n{digest}"
                ),
            },
        ]
    return [
        {
            "role": "system",
            "content": (
                "You are an expert exam setter. Create accurate, clear, well-calibrated quiz questions "
                "on the requested topic. Return valid JSON only."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Generate exactly {num_questions} UNIQUE questions about: {topic} at {difficulty} difficulty.\n"
                f"STRICT RULE: every question's \"qtype\" MUST be exactly one of these: [{type_list}].\n"
                f"Type requirements: {guides}.\n"
                "Rules:\n"
                "- For 'mcq', provide exactly 4 distinct, meaningful options with one correct answer.\n"
                "- Vary the position of the correct answer; do not always put it first.\n"
                "- Do not repeat or rephrase the same question.\n"
                "- 'correct_answer' must exactly match one of the options for mcq/truefalse.\n"
                "- Set source_page to null since there is no uploaded PDF.\n"
                "- For short/conceptual/application, options may be an empty list.\n\n"
                f"Return JSON matching exactly this schema:\n{schema}"
            ),
        },
    ]


# --------------------------------------------------------------------------- #
# Flashcards
# --------------------------------------------------------------------------- #
FLASHCARD_SYSTEM = (
    "You are an expert at creating effective study flashcards. " + NO_FABRICATION +
    " Return valid JSON only."
)


def flashcard_messages(digest: str, num_cards: int, topic: str | None) -> list[dict]:
    topic_line = f"Focus on the topic: {topic}." if topic else "Cover the key concepts of the document."
    schema = (
        '{\n'
        '  "cards": [\n'
        '    {"front": "question/concept", "back": "answer/explanation",\n'
        '     "keywords": ["kw1", "kw2"], "topic": "topic label", "source_page": 1}\n'
        '  ]\n'
        '}'
    )
    if digest.strip():
        return [
            {"role": "system", "content": FLASHCARD_SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Create exactly {num_cards} UNIQUE flashcards. {topic_line}\n"
                    "Each card covers one distinct concept. Front = a focused question or term; "
                    "Back = a clear, self-contained explanation grounded in the source.\n\n"
                    f"Return JSON matching exactly this schema:\n{schema}\n\n"
                    f"SOURCE MATERIAL:\n\n{digest}"
                ),
            },
        ]
    return [
        {
            "role": "system",
            "content": (
                "You are an expert at creating effective study flashcards. Create accurate, memorable "
                "flashcards for the requested topic. Return valid JSON only."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Create exactly {num_cards} UNIQUE flashcards covering: {topic}.\n"
                "Each card covers one distinct key concept. Front = focused question or term; "
                "Back = crisp, clear explanation. Set source_page to null since there is no PDF.\n\n"
                f"Return JSON matching exactly this schema:\n{schema}"
            ),
        },
    ]


# --------------------------------------------------------------------------- #
# Visualizations
# --------------------------------------------------------------------------- #
VIZ_SYSTEM = (
    "You are an information-visualization designer. " + NO_FABRICATION +
    " Build diagrams strictly from the SOURCE MATERIAL. Return valid JSON only."
)

VIZ_GUIDE = {
    "flowchart": (
        "a clear directed flowchart of the process/algorithm/steps with start, process, "
        "decision (branching Yes/No), and end nodes, plus labelled edges (loops allowed)"
    ),
    "mindmap": "a central topic with radiating branches and sub-branches of related concepts",
    "concept_map": "concepts connected by labelled relationships (labelled edges)",
    "process": "a linear/ordered process with sequential stages and clear transitions",
    "comparison": "a comparison of two or more things with shared criteria",
    "hierarchy": "a hierarchical/tree structure of categories and members",
    "knowledge_graph": "an interconnected graph of concepts and their relationships",
}


def visualization_messages(digest: str, viz_type: str, topic: str | None) -> list[dict]:
    guide = VIZ_GUIDE.get(viz_type, VIZ_GUIDE["mindmap"])
    topic_line = f"Focus on the topic: {topic}." if topic else "Base it on the main content of the document."
    schema = (
        '{\n'
        '  "title": "string",\n'
        '  "description": "one line describing the diagram",\n'
        '  "nodes": [{"id": "n1", "label": "short label (2-6 words)", "type": "start|process|decision|end|concept", '
        '"group": "category", "explanation": "1-2 sentence explanation of this step/concept"}],\n'
        '  "edges": [{"source": "n1", "target": "n2", "label": "relationship or branch label (e.g. Yes, No, Next)"}]\n'
        '}'
    )
    rules = (
        "Rules:\n"
        "- Include between 6 and 16 well-connected nodes with concise, accurate labels (2-6 words).\n"
        "- Every node must include a helpful 'explanation' (1-2 sentences).\n"
        "- Every edge must reference existing node IDs and include a concise 'label' where helpful.\n"
        "- For 'flowchart' or 'process', mark the first node type='start', final node(s) type='end', "
        "conditional branches type='decision' (with two outgoing edges labeled e.g. 'Yes' and 'No'), "
        "and regular steps type='process'.\n"
    )
    if digest.strip():
        return [
            {"role": "system", "content": VIZ_SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Create {guide}. {topic_line}\n"
                    "Every node and edge must reflect real content/relationships from the source.\n"
                    f"{rules}\n"
                    f"Return JSON matching exactly this schema:\n{schema}\n\n"
                    f"SOURCE MATERIAL:\n\n{digest}"
                ),
            },
        ]
    return [
        {
            "role": "system",
            "content": (
                "You are an expert information-visualization designer. Build accurate, clear, "
                "educational diagrams tailored to the user's topic. Return valid JSON only."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Create {guide} specifically for the topic: {topic}.\n"
                f"{rules}\n"
                f"Return JSON matching exactly this schema:\n{schema}"
            ),
        },
    ]


# --------------------------------------------------------------------------- #
# Knowledge graph
# --------------------------------------------------------------------------- #
KG_SYSTEM = (
    "You are a curriculum analyst. " + NO_FABRICATION +
    " Identify the true conceptual structure of the source. Return valid JSON only."
)


def knowledge_graph_messages(digest: str, topic: str | None) -> list[dict]:
    topic_line = f"Focus on the topic: {topic}." if topic else "Cover the whole document."
    schema = (
        '{\n'
        '  "title": "string",\n'
        '  "summary": "short overview of the conceptual structure",\n'
        '  "nodes": [{"id": "n1", "label": "concept", "level": "main|sub|concept",\n'
        '             "explanation": "clear explanation of what it is", "page": 1}],\n'
        '  "edges": [{"source": "n1", "target": "n2", "label": "relationship", "type": "contains|depends_on|related"}]\n'
        '}'
    )
    if digest.strip():
        return [
            {"role": "system", "content": KG_SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Build a knowledge graph of the main topics, subtopics and key concepts. {topic_line}\n"
                    "Include a top 'main' topic node, its 'sub' topics, and important 'concept' nodes. "
                    "Use between 8 and 20 nodes and at least 8 edges. "
                    "Add meaningful edges with relationship labels (contains / depends_on / related).\n\n"
                    f"Return JSON matching exactly this schema:\n{schema}\n\n"
                    f"SOURCE MATERIAL:\n\n{digest}"
                ),
            },
        ]
    return [
        {
            "role": "system",
            "content": (
                "You are a curriculum analyst. Map the true conceptual structure of the requested "
                "topic accurately and thoroughly. Return valid JSON only."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Build a knowledge graph of the main topics, subtopics and key concepts for: {topic}.\n"
                "Include a top 'main' topic node, its 'sub' topics, and important 'concept' nodes. "
                "Use between 8 and 20 nodes and at least 8 edges. Set page to null since there is no PDF. "
                "Add meaningful edges with relationship labels (contains / depends_on / related).\n\n"
                f"Return JSON matching exactly this schema:\n{schema}"
            ),
        },
    ]
