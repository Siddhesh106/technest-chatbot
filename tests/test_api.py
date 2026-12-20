"""Automated pytest suite for the TechNest AI Chatbot API and dataset."""

import json
from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend.main import create_app
from backend.retriever import normalize_text

ROOT = Path(__file__).resolve().parent.parent


def _make_client(tmp_path: Path, monkeypatch, rate_limit: int = 20) -> TestClient:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", str(rate_limit))
    app = create_app()
    return TestClient(app)


def test_health(tmp_path: Path, monkeypatch) -> None:
    client = _make_client(tmp_path, monkeypatch)
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_chat_retrieval_returns(tmp_path: Path, monkeypatch) -> None:
    client = _make_client(tmp_path, monkeypatch)
    res = client.post(
        "/api/chat",
        json={"message": "how do I return my order", "session_id": "t1"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["intent"] == "returns"
    assert body["source"] == "retrieval"
    assert body["confidence"] >= 0.55
    assert body["message_id"].startswith("m_")
    assert len(body["quick_replies"]) > 0


def test_chat_static_fallback_without_key(tmp_path: Path, monkeypatch) -> None:
    client = _make_client(tmp_path, monkeypatch)
    res = client.post(
        "/api/chat",
        json={"message": "tell me a joke about cats", "session_id": "t2"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["intent"] is None
    assert body["source"] == "fallback"
    assert "Talk to human" in body["quick_replies"]


def test_chat_generative_and_error_fallback(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "gen.db"))
    app = create_app()

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = MagicMock(
        text="TechNest ships within India and the United States only."
    )
    app.state.generator._client = mock_client
    client = TestClient(app)

    ok_res = client.post(
        "/api/chat",
        json={"message": "can you deliver to canada", "session_id": "t3"},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["source"] == "generative"
    assert "India" in ok_res.json()["reply"]

    mock_client.models.generate_content.side_effect = TimeoutError("timeout")
    err_res = client.post(
        "/api/chat",
        json={"message": "can you deliver to canada", "session_id": "t3"},
    )
    assert err_res.status_code == 200
    assert err_res.json()["source"] == "fallback"


def test_chat_validation_errors(tmp_path: Path, monkeypatch) -> None:
    client = _make_client(tmp_path, monkeypatch)
    blank = client.post("/api/chat", json={"message": "   ", "session_id": "t4"})
    assert blank.status_code == 422

    too_long = client.post("/api/chat", json={"message": "a" * 501, "session_id": "t4"})
    assert too_long.status_code == 422


def test_feedback_endpoint(tmp_path: Path, monkeypatch) -> None:
    client = _make_client(tmp_path, monkeypatch)
    ok_up = client.post("/api/feedback", json={"message_id": "m_123", "rating": "up"})
    assert ok_up.status_code == 200
    assert ok_up.json() == {"status": "ok", "message_id": "m_123", "rating": "up"}

    bad = client.post("/api/feedback", json={"message_id": "m_123", "rating": "meh"})
    assert bad.status_code == 422


def test_rate_limit(tmp_path: Path, monkeypatch) -> None:
    client = _make_client(tmp_path, monkeypatch, rate_limit=2)
    assert client.post("/api/chat", json={"message": "hi", "session_id": "rl"}).status_code == 200
    assert client.post("/api/chat", json={"message": "hi", "session_id": "rl"}).status_code == 200
    limited = client.post("/api/chat", json={"message": "hi", "session_id": "rl"})
    assert limited.status_code == 429


def test_dataset_invariants() -> None:
    intents = json.loads((ROOT / "backend" / "data" / "intents.json").read_text(encoding="utf-8"))["intents"]
    assert len(intents) == 15
    training = {normalize_text(p) for item in intents for p in item["patterns"]}

    questions = json.loads((ROOT / "tests" / "test_questions.json").read_text(encoding="utf-8"))["questions"]
    assert len(questions) == 75
    oos = [q for q in questions if q["expected_intent"] is None]
    assert len(oos) == 15
    assert all(normalize_text(q["text"]) not in training for q in questions)
