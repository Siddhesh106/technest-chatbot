"""Storage interface and local SQLite backend for chat logs and feedback.

A Cloud Firestore implementation will share this same ChatStorage interface
in Phase 8 so the API routes do not need to change between local and cloud.
"""

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import threading
from typing import Optional


class ChatStorage(ABC):
    """Abstract storage interface for chat messages and user feedback."""

    @abstractmethod
    def log_message(
        self,
        message_id: str,
        session_id: str,
        user_message: str,
        reply: str,
        intent: Optional[str],
        confidence: float,
        source: str,
        latency_ms: float,
    ) -> None:
        """Persist a completed chat turn."""

    @abstractmethod
    def save_feedback(self, message_id: str, rating: str) -> bool:
        """Save thumbs up/down feedback for a message. Returns True if recorded."""


class SQLiteStorage(ChatStorage):
    """Local SQLite storage used during development and automated tests."""

    def __init__(self, db_path: str | Path = "backend/data/chatbot.db") -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_tables()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_tables(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_logs (
                    message_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    user_message TEXT NOT NULL,
                    reply TEXT NOT NULL,
                    intent TEXT,
                    confidence REAL NOT NULL,
                    source TEXT NOT NULL,
                    latency_ms REAL NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id TEXT NOT NULL,
                    rating TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def log_message(
        self,
        message_id: str,
        session_id: str,
        user_message: str,
        reply: str,
        intent: Optional[str],
        confidence: float,
        source: str,
        latency_ms: float,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_logs (
                    message_id, session_id, user_message, reply,
                    intent, confidence, source, latency_ms, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message_id,
                    session_id,
                    user_message,
                    reply,
                    intent,
                    confidence,
                    source,
                    latency_ms,
                    now,
                ),
            )
            conn.commit()

    def save_feedback(self, message_id: str, rating: str) -> bool:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO feedback (message_id, rating, created_at)
                VALUES (?, ?, ?)
                """,
                (message_id, rating, now),
            )
            conn.commit()
        return True


class FirestoreStorage(ChatStorage):
    """Cloud Firestore storage used on Google Cloud Run."""

    def __init__(self, project_id: Optional[str] = None) -> None:
        from google.cloud import firestore

        self._client = firestore.Client(project=project_id) if project_id else firestore.Client()

    def log_message(
        self,
        message_id: str,
        session_id: str,
        user_message: str,
        reply: str,
        intent: Optional[str],
        confidence: float,
        source: str,
        latency_ms: float,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        self._client.collection("chat_logs").document(message_id).set(
            {
                "message_id": message_id,
                "session_id": session_id,
                "user_message": user_message,
                "reply": reply,
                "intent": intent,
                "confidence": confidence,
                "source": source,
                "latency_ms": latency_ms,
                "created_at": now,
            }
        )

    def save_feedback(self, message_id: str, rating: str) -> bool:
        now = datetime.now(timezone.utc).isoformat()
        self._client.collection("feedback").add(
            {
                "message_id": message_id,
                "rating": rating,
                "created_at": now,
            }
        )
        return True


def create_storage(backend: str, sqlite_path: str = "backend/data/chatbot.db") -> ChatStorage:
    """Factory that returns the configured storage backend."""
    selected = backend.strip().lower()
    if selected == "sqlite":
        return SQLiteStorage(sqlite_path)
    if selected == "firestore":
        return FirestoreStorage()
    raise ValueError(f"Unsupported DB_BACKEND: {backend!r}. Use 'sqlite' or 'firestore'.")
