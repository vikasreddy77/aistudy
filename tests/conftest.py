"""Pytest fixtures: isolated database, uploads and vector store per test session."""
from __future__ import annotations

import os
import shutil
import tempfile
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# Configure an isolated environment BEFORE importing the application.
# ---------------------------------------------------------------------------
_TMP_ROOT = Path(tempfile.mkdtemp(prefix="study_companion_tests_"))
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TMP_ROOT / 'test.db'}")
os.environ.setdefault("UPLOAD_DIR", str(_TMP_ROOT / "uploads"))
os.environ.setdefault("CHROMA_DIR", str(_TMP_ROOT / "chroma_db"))
os.environ.setdefault("DEBUG", "false")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.app import create_app  # noqa: E402
from backend.database.session import init_db  # noqa: E402
from backend.config import settings  # noqa: E402

ASSETS = Path(__file__).resolve().parent / "assets"


@pytest.fixture(scope="session")
def client() -> TestClient:
    init_db()
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def ai_enabled() -> bool:
    return settings.ai_enabled


# Tests that trigger a real LLM call.  The free Groq tier enforces a low
# per-minute token budget, so space these out to avoid spurious 429s.
_AI_TEST_PREFIXES = (
    "test_chat", "test_notes", "test_quiz",
    "test_flashcards", "test_visualization", "test_knowledge_graph",
)
_AI_PACE_SECONDS = float(os.environ.get("TEST_AI_PACE_SECONDS", "25"))


@pytest.fixture(autouse=True)
def _throttle_live_ai(request: pytest.FixtureRequest) -> None:
    if settings.ai_enabled and any(
        request.node.name.startswith(prefix) for prefix in _AI_TEST_PREFIXES
    ):
        time.sleep(_AI_PACE_SECONDS)
    yield


@pytest.fixture(scope="session")
def auth_headers(client: TestClient) -> dict[str, str]:
    payload = {
        "email": "tester@example.com",
        "username": "tester",
        "password": "secret123",
        "full_name": "Test User",
    }
    response = client.post("/api/auth/register", json=payload)
    if response.status_code == 409:  # already registered
        response = client.post(
            "/api/auth/login", json={"email": payload["email"], "password": payload["password"]}
        )
    assert response.status_code in (200, 201), response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def material_document(client: TestClient, auth_headers: dict[str, str]) -> dict:
    return _upload_and_wait(client, auth_headers, ASSETS / "sample_material.pdf", "material")


@pytest.fixture(scope="session")
def syllabus_document(client: TestClient, auth_headers: dict[str, str]) -> dict:
    return _upload_and_wait(client, auth_headers, ASSETS / "sample_syllabus.pdf", "syllabus")


def _upload_and_wait(
    client: TestClient, headers: dict[str, str], path: Path, doc_kind: str, timeout: float = 180.0
) -> dict:
    import time

    with path.open("rb") as fh:
        response = client.post(
            "/api/documents",
            headers=headers,
            files={"file": (path.name, fh, "application/pdf")},
            data={"doc_kind": doc_kind},
        )
    assert response.status_code == 201, response.text
    document = response.json()
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = client.get(f"/api/documents/{document['id']}/status", headers=headers).json()
        if status["status"] in {"ready", "failed"}:
            return status
        time.sleep(0.5)
    raise TimeoutError(f"Document {document['id']} did not finish processing")


@pytest.fixture(scope="session", autouse=True)
def _cleanup() -> None:
    yield
    shutil.rmtree(_TMP_ROOT, ignore_errors=True)
