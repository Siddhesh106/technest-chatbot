"""TF-IDF intent retrieval engine for the TechNest chatbot.

Builds a combined word + character n-gram TF-IDF index once at startup and
matches user messages using cosine similarity.
"""

from dataclasses import dataclass
import json
from pathlib import Path
import random
import re
from typing import Optional

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.pipeline import FeatureUnion

DEFAULT_INTENTS_PATH = Path(__file__).resolve().parent / "data" / "intents.json"


def normalize_text(text: str) -> str:
    """Lowercase, trim, and collapse repeated whitespace."""
    return re.sub(r"\s+", " ", text.strip().lower())


@dataclass
class RetrievalResult:
    """Result returned by IntentRetriever.predict()."""

    intent: Optional[str]
    best_intent: str
    confidence: float
    matched: bool
    reply: Optional[str]
    quick_replies: list[str]


class IntentRetriever:
    """Matches incoming messages against predefined intents via TF-IDF."""

    def __init__(self, intents_path: str | Path | None = None) -> None:
        path = Path(intents_path) if intents_path else DEFAULT_INTENTS_PATH
        raw = json.loads(path.read_text(encoding="utf-8"))

        self._responses: dict[str, list[str]] = {}
        self._quick_replies: dict[str, list[str]] = {}
        self._pattern_tags: list[str] = []
        patterns: list[str] = []

        for entry in raw.get("intents", []):
            tag = entry["tag"]
            self._responses[tag] = list(entry.get("responses", []))
            self._quick_replies[tag] = list(entry.get("quick_replies", []))
            for pattern in entry.get("patterns", []):
                normalized = normalize_text(pattern)
                if normalized:
                    patterns.append(normalized)
                    self._pattern_tags.append(tag)

        if not patterns:
            raise ValueError(f"No training patterns found in {path}")

        # Combine word n-grams (exact phrases, ignoring English stopwords) with
        # character n-grams (typo resilience).
        self._vectorizer = FeatureUnion(
            transformer_list=[
                (
                    "word",
                    TfidfVectorizer(
                        analyzer="word",
                        ngram_range=(1, 2),
                        stop_words="english",
                        token_pattern=r"(?u)\b\w+\b",
                        sublinear_tf=True,
                    ),
                ),
                (
                    "char",
                    TfidfVectorizer(
                        analyzer="char_wb",
                        ngram_range=(3, 5),
                        sublinear_tf=True,
                    ),
                ),
            ],
            transformer_weights={"word": 0.65, "char": 0.35},
        )
        # Fit once at startup so individual chat requests stay fast.
        self._pattern_matrix = self._vectorizer.fit_transform(patterns)
        self._word_vocab = set(self._vectorizer.transformer_list[0][1].vocabulary_.keys())

    def predict(self, message: str, threshold: float = 0.40) -> RetrievalResult:
        """Find the closest matching intent for a user message."""
        normalized = normalize_text(message)
        if not normalized:
            return RetrievalResult(
                intent=None,
                best_intent="",
                confidence=0.0,
                matched=False,
                reply=None,
                quick_replies=[],
            )

        query_vec = self._vectorizer.transform([normalized])
        scores = cosine_similarity(query_vec, self._pattern_matrix)[0]
        best_idx = int(np.argmax(scores))
        raw_confidence = float(scores[best_idx])

        # Dampen score when a multi-word query has zero in-vocabulary content words
        # (prevents OOV out-of-scope sentences from matching via stopwords/char noise).
        content_tokens = [
            tok for tok in re.findall(r"\b\w+\b", normalized)
            if tok not in ENGLISH_STOP_WORDS
        ]
        if len(content_tokens) >= 2:
            in_vocab = sum(1 for tok in content_tokens if tok in self._word_vocab)
            if in_vocab == 0:
                raw_confidence *= 0.35
            elif len(content_tokens) >= 3 and (in_vocab / len(content_tokens)) < 0.4:
                raw_confidence *= 0.55

        confidence = round(raw_confidence, 4)
        best_intent = self._pattern_tags[best_idx]
        matched = confidence >= threshold

        if matched:
            responses = self._responses.get(best_intent, [])
            reply = random.choice(responses) if responses else None
            quick_replies = list(self._quick_replies.get(best_intent, []))
            intent: Optional[str] = best_intent
        else:
            reply = None
            quick_replies = []
            intent = None

        return RetrievalResult(
            intent=intent,
            best_intent=best_intent,
            confidence=confidence,
            matched=matched,
            reply=reply,
            quick_replies=quick_replies,
        )


if __name__ == "__main__":
    retriever = IntentRetriever()
    samples = [
        "how do I return my order",
        "shiping time",
        "hi",
        "what is the weather in Mars",
    ]
    for sample in samples:
        res = retriever.predict(sample)
        print(
            f"{sample!r} -> intent={res.intent} (best={res.best_intent}), "
            f"confidence={res.confidence}, matched={res.matched}"
        )
