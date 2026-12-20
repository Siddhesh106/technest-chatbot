"""Offline evaluation script for the TechNest TF-IDF retrieval engine.

Checks that none of the 75 test questions appear in intents.json training
patterns, sweeps confidence thresholds, and reports real accuracy & latency.
"""

import json
import os
from pathlib import Path
import statistics
import time

from backend.retriever import IntentRetriever, normalize_text

ROOT = Path(__file__).resolve().parent.parent
INTENTS_PATH = ROOT / "backend" / "data" / "intents.json"
TEST_QUESTIONS_PATH = ROOT / "tests" / "test_questions.json"


def evaluate_threshold(
    retriever: IntentRetriever,
    questions: list[dict],
    threshold: float,
) -> dict:
    in_scope_total = 0
    in_scope_correct = 0
    oos_total = 0
    oos_rejected = 0
    latencies_ms: list[float] = []
    misses: list[dict] = []

    for item in questions:
        text = item["text"]
        expected = item["expected_intent"]

        start = time.perf_counter()
        res = retriever.predict(text, threshold=threshold)
        latencies_ms.append((time.perf_counter() - start) * 1000)

        if expected is None:
            oos_total += 1
            if not res.matched:
                oos_rejected += 1
            else:
                misses.append(
                    {
                        "type": "false_positive_oos",
                        "text": text,
                        "predicted": res.intent,
                        "confidence": res.confidence,
                    }
                )
        else:
            in_scope_total += 1
            if res.matched and res.intent == expected:
                in_scope_correct += 1
            else:
                misses.append(
                    {
                        "type": "in_scope_miss",
                        "text": text,
                        "expected": expected,
                        "predicted": res.intent,
                        "best_intent": res.best_intent,
                        "confidence": res.confidence,
                    }
                )

    return {
        "threshold": threshold,
        "in_scope_correct": in_scope_correct,
        "in_scope_total": in_scope_total,
        "in_scope_accuracy": round((in_scope_correct / in_scope_total) * 100, 2),
        "oos_rejected": oos_rejected,
        "oos_total": oos_total,
        "oos_rejection_rate": round((oos_rejected / oos_total) * 100, 2),
        "median_latency_ms": round(statistics.median(latencies_ms), 3),
        "p95_latency_ms": round(sorted(latencies_ms)[int(len(latencies_ms) * 0.95)], 3),
        "misses": misses,
    }


def main() -> None:
    intents_raw = json.loads(INTENTS_PATH.read_text(encoding="utf-8"))
    training_patterns = {
        normalize_text(p)
        for intent in intents_raw["intents"]
        for p in intent["patterns"]
    }

    questions = json.loads(TEST_QUESTIONS_PATH.read_text(encoding="utf-8"))["questions"]
    overlap = [q["text"] for q in questions if normalize_text(q["text"]) in training_patterns]
    if overlap:
        raise ValueError(f"Test questions overlap with training patterns: {overlap}")

    retriever = IntentRetriever()
    print(f"Loaded {len(questions)} unseen test questions (0 training overlap).\n")
    print("Threshold sweep:")
    for t in (0.40, 0.45, 0.50, 0.55, 0.60, 0.65):
        summary = evaluate_threshold(retriever, questions, threshold=t)
        print(
            f"  threshold={t:.2f} | in_scope={summary['in_scope_correct']}/{summary['in_scope_total']} "
            f"({summary['in_scope_accuracy']}%) | oos_rejected={summary['oos_rejected']}/{summary['oos_total']} "
            f"({summary['oos_rejection_rate']}%) | median={summary['median_latency_ms']} ms"
        )

    active_threshold = float(os.getenv("CONFIDENCE_THRESHOLD", "0.40"))
    report = evaluate_threshold(retriever, questions, threshold=active_threshold)
    print(f"\nActive CONFIDENCE_THRESHOLD={active_threshold:.2f} details:")
    print(json.dumps({k: v for k, v in report.items() if k != "misses"}, indent=2))
    if report["misses"]:
        print("\nMisses / false positives:")
        for m in report["misses"]:
            print(" ", m)


if __name__ == "__main__":
    main()
