"""Generative fallback powered by the Google Gemini API (google-genai SDK).

Called only when TF-IDF retrieval confidence is below CONFIDENCE_THRESHOLD and
GEMINI_API_KEY is configured. Answers are grounded strictly on business_info.md
with an 8-second timeout; any error returns None so the API falls back safely.
"""

import logging
import os
from pathlib import Path
from typing import Optional

from google import genai
from google.genai import types

DEFAULT_BUSINESS_INFO_PATH = Path(__file__).resolve().parent / "data" / "business_info.md"
DEFAULT_MODEL = "gemini-flash-latest"
TIMEOUT_MS = 8_000

logger = logging.getLogger(__name__)


class GeminiGenerator:
    """Wrapper around google-genai Client for grounded store-info answers."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        business_info_path: str | Path | None = None,
    ) -> None:
        resolved_key = (api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()
        self.model = (model or os.getenv("GEMINI_MODEL", DEFAULT_MODEL)).strip() or DEFAULT_MODEL

        info_path = Path(business_info_path) if business_info_path else DEFAULT_BUSINESS_INFO_PATH
        self._business_info = info_path.read_text(encoding="utf-8")

        self._system_instruction = (
            "You are TechNest's customer support assistant. "
            "Answer the customer's question using ONLY the store information below. "
            "Do not invent prices, policies, products, or personal order data. "
            "If the store information does not cover the question, politely say you "
            "do not have that information and suggest talking to a human agent or "
            "emailing support@technest.example. Keep replies concise (1-3 sentences).\n\n"
            f"STORE INFORMATION:\n{self._business_info}"
        )

        self._client: Optional[genai.Client] = None
        if resolved_key:
            self._client = genai.Client(
                api_key=resolved_key,
                http_options=types.HttpOptions(timeout=TIMEOUT_MS),
            )

    @property
    def is_enabled(self) -> bool:
        """Return True when a Gemini API key is configured."""
        return self._client is not None

    def generate_reply(self, user_message: str) -> Optional[str]:
        """Generate a grounded reply, or return None if disabled or on error."""
        if not self._client:
            return None

        try:
            response = self._client.models.generate_content(
                model=self.model,
                contents=user_message,
                config=types.GenerateContentConfig(
                    system_instruction=self._system_instruction,
                    temperature=0.2,
                    max_output_tokens=250,
                ),
            )
            text = (response.text or "").strip()
            return text or None
        except Exception as exc:
            logger.warning("Gemini fallback failed: %s", exc)
            return None
