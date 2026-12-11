"""Train the multilingual TF-IDF + Softmax Logistic Regression model on 600 synthetic tickets.

Runs 5-fold stratified cross-validation to measure out-of-sample accuracy per language,
then trains the production model on all 600 tickets and saves /data/ml_model.json.

Usage:
    python -m scripts.train_ml_model
"""

from __future__ import annotations

import json
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from app.services.ml_model import (
    MultilingualTicketMLModel,
    SparseSoftmaxClassifier,
    TfidfVectorizerLite,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = REPO_ROOT / "data" / "synthetic_tickets.json"
MODEL_PATH = REPO_ROOT / "data" / "ml_model.json"
TRAIN_REPORT_PATH = REPO_ROOT / "data" / "ml_training_report.json"

DATASET_LANG_TO_CODE = {
    "english": "en",
    "hindi": "hi",
    "bangla": "bn",
    "hinglish": "hinglish",
    "banglish": "banglish",
}
LANGUAGE_ORDER = ["english", "hindi", "bangla", "hinglish", "banglish"]


def _build_bundle(
    docs: List[str],
    langs: List[str],
    cats: List[str],
    urgs: List[str],
) -> MultilingualTicketMLModel:
    vec = TfidfVectorizerLite(min_df=3).fit(docs)
    X = vec.transform(docs)

    lang_clf = SparseSoftmaxClassifier(lr=1.0, l2_reg=5e-5, epochs=15, seed=42).fit(X, langs)
    cat_clf = SparseSoftmaxClassifier(lr=1.0, l2_reg=5e-5, epochs=18, seed=42).fit(X, cats)
    urg_clf = SparseSoftmaxClassifier(lr=1.0, l2_reg=5e-5, epochs=18, seed=42).fit(X, urgs)

    return MultilingualTicketMLModel(
        vectorizer=vec,
        language_clf=lang_clf,
        category_clf=cat_clf,
        urgency_clf=urg_clf,
    )


def run_training() -> dict:
    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset not found at {DATASET_PATH}")

    t0 = time.perf_counter()
    records: List[dict] = json.loads(DATASET_PATH.read_text(encoding="utf-8"))

    # Assign stratified 5 folds grouped by (language, category)
    grouped: Dict[tuple[str, str], List[int]] = defaultdict(list)
    for idx, rec in enumerate(records):
        grouped[(rec["language"], rec["category"])].append(idx)

    fold_of = [0] * len(records)
    for _key, idxs in grouped.items():
        for pos, idx in enumerate(idxs):
            fold_of[idx] = pos % 5

    cv_stats: Dict[str, dict] = defaultdict(
        lambda: {"total": 0, "lang_ok": 0, "cat_ok": 0, "urg_ok": 0}
    )

    for fold in range(5):
        train_idx = [i for i in range(len(records)) if fold_of[i] != fold]
        test_idx = [i for i in range(len(records)) if fold_of[i] == fold]

        train_docs = [f"{records[i]['subject']}\n{records[i]['body']}" for i in train_idx]
        train_langs = [DATASET_LANG_TO_CODE[records[i]["language"]] for i in train_idx]
        train_cats = [records[i]["category"] for i in train_idx]
        train_urgs = [records[i]["urgency"] for i in train_idx]

        fold_model = _build_bundle(train_docs, train_langs, train_cats, train_urgs)

        for i in test_idx:
            rec = records[i]
            pred = fold_model.predict(rec["subject"], rec["body"])
            b = cv_stats[rec["language"]]
            b["total"] += 1
            if pred.detected_language == DATASET_LANG_TO_CODE[rec["language"]]:
                b["lang_ok"] += 1
            if pred.category == rec["category"]:
                b["cat_ok"] += 1
            if pred.urgency == rec["urgency"]:
                b["urg_ok"] += 1

    per_language_cv = {}
    for lang_name in LANGUAGE_ORDER:
        b = cv_stats[lang_name]
        n = b["total"] or 1
        per_language_cv[lang_name] = {
            "total": b["total"],
            "language_accuracy": round(b["lang_ok"] / n, 4),
            "category_accuracy": round(b["cat_ok"] / n, 4),
            "urgency_accuracy": round(b["urg_ok"] / n, 4),
        }

    macro_cv = {
        "language_accuracy": round(
            sum(v["language_accuracy"] for v in per_language_cv.values()) / len(per_language_cv), 4
        ),
        "category_accuracy": round(
            sum(v["category_accuracy"] for v in per_language_cv.values()) / len(per_language_cv), 4
        ),
        "urgency_accuracy": round(
            sum(v["urgency_accuracy"] for v in per_language_cv.values()) / len(per_language_cv), 4
        ),
    }

    # Train final production model on all 600 labelled tickets
    all_docs = [f"{r['subject']}\n{r['body']}" for r in records]
    all_langs = [DATASET_LANG_TO_CODE[r["language"]] for r in records]
    all_cats = [r["category"] for r in records]
    all_urgs = [r["urgency"] for r in records]

    final_model = _build_bundle(all_docs, all_langs, all_cats, all_urgs)
    elapsed = round(time.perf_counter() - t0, 2)

    metadata = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_size": len(records),
        "vocab_size": len(final_model.vectorizer.idf),
        "algorithm": "TF-IDF (word 1-2 grams + char 3-5 grams) + L2 Softmax Logistic Regression",
        "training_seconds": elapsed,
        "five_fold_cv_macro": macro_cv,
        "five_fold_cv_per_language": per_language_cv,
    }
    final_model.metadata = metadata
    final_model.save(MODEL_PATH)
    TRAIN_REPORT_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def main() -> None:
    meta = run_training()
    print(f"Trained ML model in {meta['training_seconds']}s -> {MODEL_PATH}")
    print(f"Vocabulary size: {meta['vocab_size']} features")
    print("\n5-Fold Stratified Cross-Validation Accuracy (out-of-sample):")
    print("-" * 62)
    print(f"{'Language':<12} {'N':>4} {'Lang Acc':>12} {'Cat Acc':>12} {'Urg Acc':>12}")
    print("-" * 62)
    for lang_name, m in meta["five_fold_cv_per_language"].items():
        print(
            f"{lang_name:<12} {m['total']:>4} "
            f"{m['language_accuracy']*100:>11.1f}% "
            f"{m['category_accuracy']*100:>11.1f}% "
            f"{m['urgency_accuracy']*100:>11.1f}%"
        )
    print("-" * 62)
    macro = meta["five_fold_cv_macro"]
    print(
        f"{'MACRO AVG':<12} {meta['dataset_size']:>4} "
        f"{macro['language_accuracy']*100:>11.1f}% "
        f"{macro['category_accuracy']*100:>11.1f}% "
        f"{macro['urgency_accuracy']*100:>11.1f}%"
    )


if __name__ == "__main__":
    main()
