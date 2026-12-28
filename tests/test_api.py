"""End-to-end functional tests mapped to the 10 mandatory tests.

Run with:  .venv/bin/python -m pytest tests -v

AI-dependent tests (chat, notes, quiz, flashcards, visualizations, knowledge
graph) automatically assert the correct "not configured" behaviour when no
GROQ_API_KEY is present, and full grounded behaviour when it is.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ASSETS = Path(__file__).resolve().parent / "assets"


def _is_ai_unavailable(response) -> bool:
    if response.status_code != 503:
        return False
    detail = response.json().get("detail", {})
    return detail.get("code") == "ai_not_configured"


# --------------------------------------------------------------------------- #
# Basic health / auth
# --------------------------------------------------------------------------- #
def test_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_register_login_and_me(client: TestClient, auth_headers: dict) -> None:
    me = client.get("/api/auth/me", headers=auth_headers)
    assert me.status_code == 200
    assert me.json()["email"] == "tester@example.com"


def test_duplicate_registration_rejected(client: TestClient) -> None:
    payload = {"email": "tester@example.com", "username": "tester", "password": "secret123"}
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 409


def test_unauthenticated_access_rejected(client: TestClient) -> None:
    assert client.get("/api/documents").status_code == 401


# --------------------------------------------------------------------------- #
# TEST 1 - PDF upload & extraction
# --------------------------------------------------------------------------- #
def test_pdf_upload_and_extraction(client: TestClient, auth_headers: dict) -> None:
    with (ASSETS / "sample_material.pdf").open("rb") as fh:
        response = client.post(
            "/api/documents",
            headers=auth_headers,
            files={"file": ("sample_material.pdf", fh, "application/pdf")},
        )
    assert response.status_code == 201, response.text
    doc_id = response.json()["id"]

    import time
    for _ in range(240):
        status = client.get(f"/api/documents/{doc_id}/status", headers=auth_headers).json()
        if status["status"] in {"ready", "failed"}:
            break
        time.sleep(0.5)

    assert status["status"] == "ready", status
    assert status["page_count"] == 6
    assert status["char_count"] > 1000
    assert status["chunk_count"] >= 6

    detail = client.get(f"/api/documents/{doc_id}", headers=auth_headers).json()
    assert len(detail["pages"]) >= 1
    assert "photosynthesis" in detail["pages"][0]["text"].lower()


def test_scanned_pdf_uses_ocr(client: TestClient, auth_headers: dict) -> None:
    response = client.post(
        "/api/documents",
        headers=auth_headers,
        files={"file": ("sample_scanned.pdf", (ASSETS / "sample_scanned.pdf").read_bytes(), "application/pdf")},
    )
    assert response.status_code == 201, response.text
    doc_id = response.json()["id"]

    import time
    for _ in range(300):
        status = client.get(f"/api/documents/{doc_id}/status", headers=auth_headers).json()
        if status["status"] in {"ready", "failed"}:
            break
        time.sleep(0.5)
    assert status["status"] == "ready", status
    assert status["ocr_page_count"] >= 1
    assert status["extraction_method"] in {"ocr", "mixed"}


# --------------------------------------------------------------------------- #
# TEST 10 - Error handling
# --------------------------------------------------------------------------- #
def test_invalid_file_type_rejected(client: TestClient, auth_headers: dict) -> None:
    response = client.post(
        "/api/documents",
        headers=auth_headers,
        files={"file": ("not_a_pdf.txt", b"hello world", "text/plain")},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "validation_error"


def test_empty_file_rejected(client: TestClient, auth_headers: dict) -> None:
    response = client.post(
        "/api/documents",
        headers=auth_headers,
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert response.status_code in (400, 422)


def test_fake_pdf_header_rejected(client: TestClient, auth_headers: dict) -> None:
    response = client.post(
        "/api/documents",
        headers=auth_headers,
        files={"file": ("fake.pdf", b"not really a pdf at all", "application/pdf")},
    )
    assert response.status_code == 422


def test_missing_document_returns_404(client: TestClient, auth_headers: dict) -> None:
    assert client.get("/api/documents/999999", headers=auth_headers).status_code == 404


# --------------------------------------------------------------------------- #
# TEST 4/5/6/7/2/3 - AI features
# --------------------------------------------------------------------------- #
def test_chat_grounded_answer(client: TestClient, auth_headers: dict, material_document: dict, ai_enabled: bool) -> None:
    response = client.post(
        "/api/chat/ask",
        headers=auth_headers,
        json={
            "question": "Where do the light-dependent reactions take place?",
            "document_ids": [material_document["id"]],
        },
    )
    if not ai_enabled:
        assert _is_ai_unavailable(response), response.text
        return
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["found_in_document"] is True
    assert "thylakoid" in body["answer"].lower()
    assert body["citations"]


def test_chat_missing_information(client: TestClient, auth_headers: dict, material_document: dict, ai_enabled: bool) -> None:
    response = client.post(
        "/api/chat/ask",
        headers=auth_headers,
        json={
            "question": "What is the capital city of Australia and its population?",
            "document_ids": [material_document["id"]],
        },
    )
    if not ai_enabled:
        # With no AI key we either report "AI not configured" (when relevant
        # context exists) or a grounded NOT_FOUND (when nothing matches).
        assert response.status_code == 200 or _is_ai_unavailable(response), response.text
        if response.status_code == 200:
            assert response.json()["found_in_document"] is False
        return
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["found_in_document"] is False


def test_notes_generation(client: TestClient, auth_headers: dict, material_document: dict, ai_enabled: bool) -> None:
    response = client.post(
        "/api/notes",
        headers=auth_headers,
        json={"document_ids": [material_document["id"]], "note_type": "chapter", "style": "medium"},
    )
    if not ai_enabled:
        assert _is_ai_unavailable(response), response.text
        return
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["sections"]
    assert len(body["content"]) > 200


def test_quiz_generation_and_submission(client: TestClient, auth_headers: dict, material_document: dict, ai_enabled: bool) -> None:
    response = client.post(
        "/api/quizzes",
        headers=auth_headers,
        json={
            "document_ids": [material_document["id"]],
            "num_questions": 10,
            "question_types": ["mcq"],
            "difficulty": "medium",
        },
    )
    if not ai_enabled:
        assert _is_ai_unavailable(response), response.text
        return

    assert response.status_code == 200, response.text
    quiz = response.json()
    assert len(quiz["questions"]) >= 10

    positions = set()
    for question in quiz["questions"]:
        options = question["options"]
        assert len(options) == 4, question
        assert len(set(options)) == 4, f"duplicate options: {question}"
        assert "correct_answer" not in question  # never leak answers

    # Verify correctness by asking the DB through a submission round-trip.
    answers = [{"question_id": q["id"], "answer": q["options"][0]} for q in quiz["questions"]]
    submit = client.post(
        f"/api/quizzes/{quiz['id']}/submit",
        headers=auth_headers,
        json={"answers": answers, "time_taken_seconds": 120},
    )
    assert submit.status_code == 200, submit.text
    result = submit.json()
    assert result["attempt"]["total_questions"] >= 10
    for item in result["results"]:
        assert item["correct_answer"]
        assert len(item["options"]) == 4
        positions.add(item["options"].index(item["correct_answer"]))

    # Correct answers must not always sit in the same position.
    assert len(positions) >= 2, f"correct answer position not randomised: {positions}"


def test_flashcards_generation(client: TestClient, auth_headers: dict, material_document: dict, ai_enabled: bool) -> None:
    response = client.post(
        "/api/flashcards",
        headers=auth_headers,
        json={"document_ids": [material_document["id"]], "num_cards": 10},
    )
    if not ai_enabled:
        assert _is_ai_unavailable(response), response.text
        return
    assert response.status_code == 200, response.text
    cards = response.json()
    assert len(cards) >= 10
    fronts = [c["front"] for c in cards]
    assert len(set(fronts)) == len(fronts)

    card = cards[0]
    review = client.post(
        f"/api/flashcards/{card['id']}/review", headers=auth_headers, json={"status": "learned"}
    )
    assert review.status_code == 200
    assert review.json()["status"] == "learned"


def test_visualization_generation(client: TestClient, auth_headers: dict, material_document: dict, ai_enabled: bool) -> None:
    response = client.post(
        "/api/visualizations",
        headers=auth_headers,
        json={"document_ids": [material_document["id"]], "viz_type": "flowchart"},
    )
    if not ai_enabled:
        assert _is_ai_unavailable(response), response.text
        return
    assert response.status_code == 200, response.text
    spec = response.json()["spec"]
    assert len(spec["nodes"]) >= 2
    assert spec["edges"]


def test_knowledge_graph_generation(client: TestClient, auth_headers: dict, material_document: dict, ai_enabled: bool) -> None:
    response = client.post(
        "/api/knowledge-graph",
        headers=auth_headers,
        json={"document_ids": [material_document["id"]]},
    )
    if not ai_enabled:
        assert _is_ai_unavailable(response), response.text
        return
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["nodes"]) >= 2
    assert body["edges"]


# --------------------------------------------------------------------------- #
# TEST 8 - Syllabus matching (pure embeddings - runs without an AI key)
# --------------------------------------------------------------------------- #
def test_syllabus_matching(client: TestClient, auth_headers: dict, material_document: dict, syllabus_document: dict) -> None:
    response = client.post(
        "/api/syllabus/match",
        headers=auth_headers,
        json={
            "material_document_id": material_document["id"],
            "syllabus_document_id": syllabus_document["id"],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    topics = body["result"]["topics"]
    assert len(topics) >= 5
    assert 0 <= body["coverage_percentage"] <= 100

    statuses = {t["status"] for t in topics}
    assert "covered" in statuses, "Expected some syllabus topics to be covered"

    covered = [t for t in topics if t["status"] == "covered"]
    assert any("photosynthesis" in t["topic"].lower() for t in covered)


# --------------------------------------------------------------------------- #
# TEST 9 - Persistence
# --------------------------------------------------------------------------- #
def test_persistence_across_sessions(client: TestClient, auth_headers: dict, material_document: dict) -> None:
    documents = client.get("/api/documents", headers=auth_headers).json()
    assert any(d["id"] == material_document["id"] for d in documents)


def test_document_isolation_between_users(client: TestClient, auth_headers: dict, material_document: dict) -> None:
    other = client.post(
        "/api/auth/register",
        json={"email": "other@example.com", "username": "other", "password": "secret123"},
    )
    if other.status_code == 409:
        other = client.post("/api/auth/login", json={"email": "other@example.com", "password": "secret123"})
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}

    assert client.get(f"/api/documents/{material_document['id']}", headers=other_headers).status_code == 404


# --------------------------------------------------------------------------- #
# Dashboard
# --------------------------------------------------------------------------- #
def test_dashboard_uses_real_data(client: TestClient, auth_headers: dict, material_document: dict) -> None:
    response = client.get("/api/dashboard", headers=auth_headers)
    assert response.status_code == 200, response.text
    stats = response.json()["stats"]
    assert stats["total_documents"] >= 1
    assert stats["total_pages"] >= 6
    assert stats["total_chunks"] >= 6
    assert stats["ready_documents"] >= 1
    assert stats["learning_progress"] >= 0
