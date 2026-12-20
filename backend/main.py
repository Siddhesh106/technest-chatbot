"""FastAPI application for the TechNest customer support chatbot."""

from collections import defaultdict, deque
import json
import logging
import os
from pathlib import Path
import sys
import threading
import time
from typing import Literal, Optional
import uuid

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from backend.database import ChatStorage, create_storage
from backend.generator import GeminiGenerator
from backend.retriever import IntentRetriever

load_dotenv()

# Cloud Run parses single-line JSON on stdout into Cloud Logging jsonPayload.
_structured_logger = logging.getLogger("technest.audit")
if not _structured_logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _structured_logger.addHandler(_handler)
    _structured_logger.setLevel(logging.INFO)
    _structured_logger.propagate = False


def _emit_structured_log(event: str, **fields: object) -> None:
    """Emit a structured JSON log entry without personal data or secrets."""
    payload = {"severity": "INFO", "event": event, **fields}
    _structured_logger.info(json.dumps(payload))

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

STATIC_FALLBACK_REPLY = (
    "I'm not completely sure about that. Would you like to browse our products, "
    "check shipping/returns, or talk to a human support agent?"
)
STATIC_FALLBACK_QUICK_REPLIES = ["Talk to human", "Browse products", "Contact support"]


class ChatRequest(BaseModel):
    """Incoming payload for POST /api/chat."""

    message: str = Field(..., min_length=1, max_length=500)
    session_id: str = Field(default="default", min_length=1, max_length=128)

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message must not be empty.")
        if len(cleaned) > 500:
            raise ValueError("Message must be 500 characters or fewer.")
        return cleaned


class ChatResponse(BaseModel):
    """Response payload for POST /api/chat."""

    message_id: str
    reply: str
    intent: Optional[str]
    confidence: float
    source: Literal["retrieval", "generative", "fallback"]
    quick_replies: list[str]


class FeedbackRequest(BaseModel):
    """Incoming payload for POST /api/feedback."""

    message_id: str = Field(..., min_length=1, max_length=128)
    rating: Literal["up", "down"]


class FeedbackResponse(BaseModel):
    """Response payload for POST /api/feedback."""

    status: str
    message_id: str
    rating: Literal["up", "down"]


class SlidingWindowRateLimiter:
    """Simple per-IP sliding-window rate limiter (per container instance)."""

    def __init__(self, max_requests: int = 20, window_seconds: int = 60) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, client_ip: str) -> bool:
        now = time.monotonic()
        cutoff = now - self._window_seconds
        with self._lock:
            timestamps = self._hits[client_ip]
            while timestamps and timestamps[0] < cutoff:
                timestamps.popleft()
            if len(timestamps) >= self._max_requests:
                return False
            timestamps.append(now)
            return True


def _get_cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000")
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    return origins or ["http://localhost:8000"]


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(title="TechNest AI Chatbot API", version="1.0.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_get_cors_origins(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    confidence_threshold = float(os.getenv("CONFIDENCE_THRESHOLD", "0.40"))
    rate_limit = int(os.getenv("RATE_LIMIT_PER_MINUTE", "20"))
    db_backend = os.getenv("DB_BACKEND", "sqlite")
    sqlite_path = os.getenv("SQLITE_PATH", str(BASE_DIR / "backend" / "data" / "chatbot.db"))

    # Build the TF-IDF index, optional Gemini client, and storage once at startup.
    retriever = IntentRetriever()
    generator = GeminiGenerator()
    storage: ChatStorage = create_storage(db_backend, sqlite_path=sqlite_path)
    limiter = SlidingWindowRateLimiter(max_requests=rate_limit, window_seconds=60)

    app.state.retriever = retriever
    app.state.generator = generator
    app.state.storage = storage
    app.state.confidence_threshold = confidence_threshold

    if FRONTEND_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_index():
        index_file = FRONTEND_DIR / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        return {"message": "TechNest Chatbot API is running. Visit /docs for API docs."}

    @app.get("/api/health")
    def health_check() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/chat", response_model=ChatResponse)
    def chat(payload: ChatRequest, request: Request) -> ChatResponse:
        client_ip = request.client.host if request.client else "unknown"
        if not limiter.allow(client_ip):
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded. Please wait a minute before sending more messages.",
            )

        started = time.perf_counter()
        result = retriever.predict(payload.message, threshold=confidence_threshold)

        if result.matched and result.reply:
            reply = result.reply
            intent = result.intent
            source: Literal["retrieval", "generative", "fallback"] = "retrieval"
            quick_replies = result.quick_replies
        else:
            generated = generator.generate_reply(payload.message)
            if generated:
                reply = generated
                intent = None
                source = "generative"
                quick_replies = ["Browse products", "Talk to human"]
            else:
                reply = STATIC_FALLBACK_REPLY
                intent = None
                source = "fallback"
                quick_replies = list(STATIC_FALLBACK_QUICK_REPLIES)

        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        message_id = f"m_{uuid.uuid4().hex[:12]}"

        storage.log_message(
            message_id=message_id,
            session_id=payload.session_id,
            user_message=payload.message,
            reply=reply,
            intent=intent,
            confidence=result.confidence,
            source=source,
            latency_ms=latency_ms,
        )

        _emit_structured_log(
            "chat_request",
            message_id=message_id,
            intent=intent,
            confidence=result.confidence,
            source=source,
            latency_ms=latency_ms,
        )

        return ChatResponse(
            message_id=message_id,
            reply=reply,
            intent=intent,
            confidence=result.confidence,
            source=source,
            quick_replies=quick_replies,
        )

    @app.post("/api/feedback", response_model=FeedbackResponse)
    def feedback(payload: FeedbackRequest) -> FeedbackResponse:
        storage.save_feedback(message_id=payload.message_id, rating=payload.rating)
        _emit_structured_log(
            "feedback_saved",
            message_id=payload.message_id,
            rating=payload.rating,
        )
        return FeedbackResponse(
            status="ok",
            message_id=payload.message_id,
            rating=payload.rating,
        )

    return app


app = create_app()
