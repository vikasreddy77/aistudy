# AI Study Companion Portal

A **working** AI-powered study platform. Upload your PDFs and the app truly
understands their content — it answers your questions (grounded in the PDFs
with page citations, or from general knowledge when the documents don't cover
them), writes notes, generates valid quizzes and flashcards, builds diagrams /
knowledge graphs, and checks your syllabus coverage with real semantic matching.

Nothing here is faked: every AI feature reads the actual text extracted from
your uploaded documents, embeddings are stored in ChromaDB, and all state lives
in a SQLite database via SQLAlchemy.

---

## Table of contents

1. [Feature overview](#feature-overview)
2. [Tech stack](#tech-stack)
3. [Project structure](#project-structure)
4. [Prerequisites](#prerequisites)
5. [Installation](#installation)
6. [Environment configuration](#environment-configuration)
7. [Groq API setup](#groq-api-setup)
8. [Database setup](#database-setup)
9. [Running the app](#running-the-app)
10. [How the AI pipeline works](#how-the-ai-pipeline-works)
11. [Testing](#testing)
12. [API reference](#api-reference)
13. [Troubleshooting](#troubleshooting)

---

## Feature overview

| Feature | What it does |
|---|---|
| **PDF upload & reading** | Validates type/size, extracts text page-by-page, detects scanned pages, runs Tesseract OCR when needed, chunks and embeds the content. Live progress is shown and failures are surfaced honestly. |
| **AI Chat** | A ChatGPT-style assistant that answers **any** question. When you select PDFs it grounds answers in them and cites page numbers; when the documents don't cover the topic it answers from general knowledge instead of refusing. Multi-turn context retained. |
| **AI Notes** | Chapter / short / detailed notes, definitions, key points, pros & cons, examples, exam answers, topic summaries in simple / medium / detailed style. |
| **AI Quiz** | MCQs, true/false, fill-in-the-blank, short, conceptual and application questions. Four distinct options, randomized correct positions, no duplicates, explanations, timer, auto-evaluation, weak-topic analysis. |
| **AI Flashcards** | Front/back cards with keywords and source pages. Flip, shuffle, mark learned / difficult, revision mode, progress tracking. |
| **AI Visualizations** | Flowcharts, mind maps, concept maps, process & comparison diagrams and hierarchies rendered with **D3.js** — zoom, pan and export to PNG/SVG. |
| **Knowledge Graph** | Interactive concept graph; click any node to read its explanation from your PDF. |
| **Syllabus Matcher** | Compares study material against a syllabus using **embedding similarity** (not keyword matching) → covered / partial / missing topics, coverage % and study suggestions. |
| **Dashboard & Analytics** | Real statistics: documents, notes, quizzes, average score, flashcards, streak, weak topics, recent activity. |
| **Auth** | Email + password registration/login with JWT and bcrypt hashing. |

---

## Tech stack

- **Backend:** Python FastAPI · SQLite · SQLAlchemy 2.0 ORM · REST APIs
- **AI:** [Groq](https://groq.com/) (configurable LLM) · Hugging Face `sentence-transformers/all-MiniLM-L6-v2` embeddings · ChromaDB vector store · RAG
- **PDF:** PyMuPDF (fitz) for extraction/rendering · Tesseract OCR for scanned pages
- **Frontend:** HTML + vanilla JS SPA · Tailwind CSS · D3.js · marked.js

---

## Project structure

```
.
├── main.py                     # entry point (uvicorn main:app)
├── requirements.txt
├── .env.example
├── README.md
├── backend/
│   ├── app.py                  # FastAPI app factory + static hosting
│   ├── config.py               # settings (env driven)
│   ├── ai/                     # Groq client, prompts, AI service
│   ├── database/               # engine, session, Base
│   ├── models/                 # SQLAlchemy models
│   ├── schemas/                # Pydantic schemas
│   ├── pdf_processing/         # extractor + chunker
│   ├── rag/                    # embeddings, vector store, retriever
│   ├── routes/                 # REST endpoints
│   ├── services/               # business logic
│   └── utils/                  # errors, security, logging
├── frontend/
│   ├── index.html
│   ├── css/styles.css
│   └── js/                     # api, ui, charts + one module per view
├── scripts/make_sample_docs.py # generates sample PDFs for testing
├── tests/                      # pytest suite
├── chroma_db/                  # ChromaDB persistence (created at runtime)
├── uploads/                    # uploaded PDFs
├── database/                   # SQLite file
└── logs/                       # rotating application log
```

---

## Prerequisites

- **Python 3.11** (3.12 also fine; avoid 3.14 until all ML wheels ship)
- **Tesseract OCR** (for scanned PDFs only)
  - Debian/Ubuntu: `sudo apt-get install tesseract-ocr`
  - macOS: `brew install tesseract`
- A **Groq API key** (free) — see [Groq API setup](#groq-api-setup)

---

## Installation

```bash
# 1. clone / enter the project directory
cd workspace

# 2. create a virtual environment
python3.11 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. (CPU-only hosts) install the lightweight PyTorch build first
pip install torch --index-url https://download.pytorch.org/whl/cpu

# 4. install the rest
pip install -r requirements.txt

# 5. create your .env file
cp .env.example .env
#   then edit .env and set GROQ_API_KEY (see below)
```

The first run downloads the MiniLM embedding model (~90 MB) from Hugging Face
and caches it locally — no Hugging Face token is required.

---

## Environment configuration

All configuration is read from environment variables / the `.env` file. The most
important one is the Groq key; everything else has sensible defaults.

```dotenv
GROQ_API_KEY=your_api_key_here          # REQUIRED for AI features
GROQ_MODEL=openai/gpt-oss-20b           # any Groq chat model
SECRET_KEY=change-me-in-production      # JWT signing secret
DATABASE_URL=sqlite:///./database/study_companion.db
MAX_UPLOAD_MB=100
OCR_ENABLED=true
```

> The API key is **only** read on the backend and is never exposed to the
> frontend. `GET /api/system/status` reports whether a key is present, but
> never returns the key itself.

---

## Groq API setup

1. Go to <https://console.groq.com/keys> and sign in (free).
2. Click **Create API Key**, copy the value.
3. Paste it into `.env`:

   ```dotenv
   GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```

4. Optionally pick a different model with `GROQ_MODEL`. Recommended options:
   - `openai/gpt-oss-20b` (default — fast and token-efficient on the free tier)
   - `openai/gpt-oss-120b` (higher quality, but spends far more tokens per call)
   - `qwen/qwen3.8-27b`
   - `llama-3.3-70b-versatile` (available only if enabled for your key)

   > **Free-tier tip:** Groq's free tier allows roughly **8000 tokens/minute**.
   > Large reasoning models burn thousands of hidden "reasoning" tokens even for
   > small prompts, which can trigger `429` rate-limit errors. `gpt-oss-20b` is
   > the most reliable default; the client also retries with backoff automatically.

5. Restart the server. The header badge shows **“AI ready”** when a key is
   detected, or **“AI key not set”** otherwise.

> Everything except the LLM-backed generators still works without a key:
> PDF upload/OCR, embeddings, syllabus matching and the dashboard.

---

## Database setup

No manual step is needed — the SQLite schema is created automatically on
startup (`init_db()` in the FastAPI lifespan). Tables include: `users`,
`documents`, `document_pages`, `chunks`, `chat_sessions`, `chat_messages`,
`notes`, `quizzes`, `quiz_questions`, `quiz_attempts`, `quiz_answers`,
`flashcards`, `study_activities`, `syllabus_analyses`, `visualizations` and
`knowledge_graphs`.

To start from a clean slate, stop the server and delete:

```bash
rm -f database/study_companion.db*      # resets the database
rm -rf chroma_db/*                      # resets the vector index
rm -f uploads/*.pdf                     # removes uploaded files
```

---

## Running the app

```bash
source .venv/bin/activate
python main.py
#   or:
uvicorn main:app --reload --port 8000
```

Then open <http://localhost:8000>.

- Interactive API docs: <http://localhost:8000/api/docs>
- Health check: <http://localhost:8000/api/health>

The frontend is served by the same FastAPI process (no separate dev server
required).

### First steps in the UI

1. **Create an account** on the sign-in screen.
2. Go to **My Documents** → upload a PDF → watch upload → extraction → OCR →
   embedding → indexing progress.
3. Use **AI Chat**, **AI Notes**, **Quiz Generator**, **Flashcards**,
   **AI Visualizations**, **Knowledge Graph** and **Syllabus Matcher** — all
   operate on your uploaded documents.
4. To try the **Syllabus Matcher**, upload a PDF and set its type to *Syllabus*
   in the upload form, then upload a study-material PDF.

---

## How the AI pipeline works

```
PDF ──▶ PyMuPDF text extraction ──▶ scanned-page detection ──▶ Tesseract OCR
                                                                    │
                                          clean + page-aware text ◀─┘
                                                    │
                              sentence-aware chunking (page provenance)
                                                    │
                              MiniLM embeddings (384-dim, normalized)
                                                    │
                                          ChromaDB (per-document metadata)
                                                    │
   ┌────────────────────────────────────────────────┴─────────────────┐
   │  Chat → top-k retrieval → grounded answer OR general LLM reply   │
   │  Notes / Quiz / Flashcards / Diagrams → digest → Groq → validate │
   │  Syllabus match → embed topics → cosine similarity vs material   │
   └──────────────────────────────────────────────────────────────────┘
```

Key safety rules enforced in the code:

- Documents are isolated by `document_id` metadata filters — content from
  different PDFs is never mixed unless the user explicitly selects multiple.
- Quiz MCQs are validated (four distinct options, one correct) and correct
  answer positions are randomized; duplicates are removed.
- When you select PDFs, chat answers are grounded in them with page citations;
  if the documents don't cover the question, the assistant answers from general
  knowledge (clearly marked) instead of refusing.
- AI JSON output is parsed defensively and validated before use; failures raise
  typed errors with meaningful messages.

---

## Testing

### Automated tests (pytest)

The suite covers all 10 required functional test categories against real
generated PDFs:

```bash
source .venv/bin/activate
pytest -q
```

It uses an isolated temporary database, uploads directory and Chroma store, and
generates the sample documents automatically. AI-dependent assertions degrade
gracefully when no `GROQ_API_KEY` is set.

### Sample documents

Generate throw-away PDFs for manual testing:

```bash
python scripts/make_sample_docs.py
# writes tests/assets/: sample_material.pdf, sample_syllabus.pdf,
#                      sample_scanned.pdf (image-only, OCR), not_a_pdf.txt
```

### Manual end-to-end checklist

| # | Test | Expected result |
|---|---|---|
| 1 | Upload a text PDF | Page count, char count and chunks shown; preview shows the real text |
| 2 | Ask a question answered in the PDF | Grounded answer **with page citations** |
| 3 | Ask any unrelated / general question (e.g. "write a poem", "what is 17×24?") | A full answer from general knowledge, clearly marked *not from your documents* — never a refusal |
| 4 | Generate a 10-question MCQ quiz | Four meaningful options each, correct answers in varied positions, no repeats, relevant explanations |
| 5 | Generate 10 flashcards | Answers verifiable against the source pages |
| 6 | Generate chapter notes | Contain real content from the PDF |
| 7 | Generate a flowchart / mind map | Meaningful labelled nodes and connections |
| 8 | Upload syllabus + material | Covered / partial / missing topics with coverage % |
| 9 | Refresh the browser | Documents, notes, quizzes and progress persist |
| 10 | Upload an invalid / empty / scanned PDF, or stop the API key | Clear, honest error messages (no fake success) |

---

## API reference

All routes are under `/api` and (except `register`/`login`/`health`) require a
`Bearer` token.

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/register` | Create account |
| POST | `/api/auth/login` | Obtain JWT |
| GET / PATCH | `/api/auth/me` | Read / update profile |
| GET | `/api/system/status` | Public runtime config (AI on/off, limits) |
| POST / GET | `/api/documents` | Upload / list PDFs |
| GET / PATCH / DELETE | `/api/documents/{id}` | Detail (with pages) / edit / delete |
| GET | `/api/documents/{id}/status` | Live processing progress |
| POST | `/api/documents/{id}/reprocess` | Re-run the pipeline |
| POST | `/api/chat/ask` | RAG question answering |
| GET / DELETE | `/api/chat/sessions[/{id}]` | Chat history |
| POST / GET | `/api/notes` | Generate / list notes |
| POST / GET | `/api/quizzes` | Generate / list quizzes |
| POST | `/api/quizzes/{id}/submit` | Submit and auto-evaluate |
| GET | `/api/quizzes/attempts/{id}` | Review an attempt |
| POST / GET | `/api/flashcards` | Generate / list flashcards |
| GET | `/api/flashcards/stats` | Revision statistics |
| POST | `/api/flashcards/{id}/review` | Mark learned / difficult |
| POST / GET | `/api/visualizations` | Generate / list diagrams |
| POST / GET | `/api/knowledge-graph` | Generate / list knowledge graphs |
| POST | `/api/syllabus/match` | Compare material vs syllabus |
| GET | `/api/dashboard` | Dashboard statistics |

---

## Troubleshooting

| Problem | Fix |
|---|---|
| **“AI key not set” badge** | Add `GROQ_API_KEY` to `.env` and restart. |
| **Scanned PDF yields no text** | Install Tesseract and ensure it is on `PATH` (`tesseract --version`). |
| **Embedding model download fails** | Check the network/proxy; the model is fetched from Hugging Face on first use. |
| **Groq 429 / rate limit** | The client retries with exponential backoff; reduce request frequency or switch to a more token-efficient model such as `openai/gpt-oss-20b`. |
| **`pip install` fails on torch** | Install the CPU wheel first: `pip install torch --index-url https://download.pytorch.org/whl/cpu`. |
| **Port 8000 in use** | Change `PORT` in `.env` or run `uvicorn main:app --port 8080`. |
| **Reset everything** | Delete `database/*.db*`, `chroma_db/*` and `uploads/*.pdf`. |

---

## License

Provided as-is for educational use.
