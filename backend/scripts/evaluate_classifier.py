"""Evaluate multilingual ticket classifier against /data/synthetic_tickets.json.

Saves per-language and overall macro accuracy to /data/accuracy_report.json.

Usage:
    python -m scripts.evaluate_classifier
    python -m scripts.evaluate_classifier --use-llm
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from app.services.classifier import classify_ticket

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = REPO_ROOT / "data" / "synthetic_tickets.json"
REPORT_PATH = REPO_ROOT / "data" / "accuracy_report.json"

DATASET_LANG_TO_CODE = {
    "english": "en",
    "hindi": "hi",
    "bangla": "bn",
    "hinglish": "hinglish",
    "banglish": "banglish",
}

LANGUAGE_ORDER = ["english", "hindi", "bangla", "hinglish", "banglish"]


def evaluate(use_llm: bool = False) -> dict:
    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {DATASET_PATH}")

    records: List[dict] = json.loads(DATASET_PATH.read_text(encoding="utf-8"))

    stats: Dict[str, dict] = defaultdict(
        lambda: {
            "total": 0,
            "lang_correct": 0,
            "script_correct": 0,
            "category_correct": 0,
            "urgency_correct": 0,
            "confidence_sum": 0.0,
            "triage_count": 0,
        }
    )

    mismatches: List[dict] = []

    for rec in records:
        expected_lang_name = rec["language"]
        expected_lang_code = DATASET_LANG_TO_CODE[expected_lang_name]
        expected_script = rec["script"]
        expected_category = rec["category"]
        expected_urgency = rec["urgency"]

        res = classify_ticket(rec["subject"], rec["body"], allow_llm=use_llm)

        bucket = stats[expected_lang_name]
        bucket["total"] += 1
        bucket["confidence_sum"] += res.confidence_score
        if res.confidence_score < 0.75:
            bucket["triage_count"] += 1

        lang_ok = res.detected_language == expected_lang_code
        script_ok = res.detected_script == expected_script
        cat_ok = res.category == expected_category
        urg_ok = res.urgency == expected_urgency

        if lang_ok:
            bucket["lang_correct"] += 1
        if script_ok:
            bucket["script_correct"] += 1
        if cat_ok:
            bucket["category_correct"] += 1
        if urg_ok:
            bucket["urgency_correct"] += 1

        if not (lang_ok and cat_ok and urg_ok):
            mismatches.append(
                {
                    "external_id": rec.get("external_id"),
                    "expected": {
                        "language": expected_lang_code,
                        "script": expected_script,
                        "category": expected_category,
                        "urgency": expected_urgency,
                    },
                    "predicted": res.to_dict(),
                    "subject": rec["subject"],
                }
            )

    per_language = {}
    for lang_name in LANGUAGE_ORDER:
        b = stats[lang_name]
        n = b["total"] or 1
        per_language[lang_name] = {
            "language_code": DATASET_LANG_TO_CODE[lang_name],
            "total": b["total"],
            "language_accuracy": round(b["lang_correct"] / n, 4),
            "script_accuracy": round(b["script_correct"] / n, 4),
            "category_accuracy": round(b["category_correct"] / n, 4),
            "urgency_accuracy": round(b["urgency_correct"] / n, 4),
            "avg_confidence": round(b["confidence_sum"] / n, 4),
            "below_threshold_count": b["triage_count"],
        }

    macro_lang = round(
        sum(v["language_accuracy"] for v in per_language.values()) / len(per_language), 4
    )
    macro_script = round(
        sum(v["script_accuracy"] for v in per_language.values()) / len(per_language), 4
    )
    macro_cat = round(
        sum(v["category_accuracy"] for v in per_language.values()) / len(per_language), 4
    )
    macro_urg = round(
        sum(v["urgency_accuracy"] for v in per_language.values()) / len(per_language), 4
    )

    report = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_path": str(DATASET_PATH),
        "total_tickets": len(records),
        "mode": "gemini_ai+ml" if use_llm else "ml_model",
        "overall_macro_accuracy": {
            "language_accuracy": macro_lang,
            "script_accuracy": macro_script,
            "category_accuracy": macro_cat,
            "urgency_accuracy": macro_urg,
        },
        "per_language": per_language,
        "mismatch_count": len(mismatches),
        "sample_mismatches": mismatches[:15],
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate multilingual classifier accuracy.")
    parser.add_argument(
        "--use-llm",
        action="store_true",
        help="Attempt configured LLM endpoint before falling back to local classifier.",
    )
    args = parser.parse_args()

    report = evaluate(use_llm=args.use_llm)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Evaluated {report['total_tickets']} tickets ({report['mode']})")
    print("-" * 78)
    print(f"{'Language':<12} {'N':>4} {'Lang Acc':>10} {'Script Acc':>11} {'Cat Acc':>10} {'Urg Acc':>10} {'Avg Conf':>10}")
    print("-" * 78)
    for lang_name, m in report["per_language"].items():
        print(
            f"{lang_name:<12} {m['total']:>4} "
            f"{m['language_accuracy']*100:>9.1f}% "
            f"{m['script_accuracy']*100:>10.1f}% "
            f"{m['category_accuracy']*100:>9.1f}% "
            f"{m['urgency_accuracy']*100:>9.1f}% "
            f"{m['avg_confidence']:>10.2f}"
        )
    print("-" * 78)
    macro = report["overall_macro_accuracy"]
    print(
        f"{'MACRO AVG':<12} {report['total_tickets']:>4} "
        f"{macro['language_accuracy']*100:>9.1f}% "
        f"{macro['script_accuracy']*100:>10.1f}% "
        f"{macro['category_accuracy']*100:>9.1f}% "
        f"{macro['urgency_accuracy']*100:>9.1f}%"
    )
    print(f"\nReport saved to {REPORT_PATH} (mismatches: {report['mismatch_count']})")


if __name__ == "__main__":
    main()
