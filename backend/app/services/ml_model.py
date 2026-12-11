from __future__ import annotations

import json
import math
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from app.config import get_settings

TOKEN_RE = re.compile(r"[a-z0-9\u0900-\u097f\u0980-\u09ff]+")


def extract_features(text: str) -> Counter[str]:
    """Extract multilingual word unigrams, bigrams, and character 3-5 grams."""
    lowered = text.lower()
    tokens = TOKEN_RE.findall(lowered)
    feats: Counter[str] = Counter()

    for tok in tokens:
        feats[f"w:{tok}"] += 1
        # Character n-grams capture typos, inflections, and Indic subwords
        padded = f"<{tok}>"
        tlen = len(padded)
        for n in (3, 4):
            if tlen >= n:
                for i in range(tlen - n + 1):
                    feats[f"c:{padded[i : i + n]}"] += 1

    for i in range(len(tokens) - 1):
        feats[f"b:{tokens[i]}_{tokens[i + 1]}"] += 1

    dev_count = sum(1 for ch in text if 0x0900 <= ord(ch) <= 0x097F)
    ben_count = sum(1 for ch in text if 0x0980 <= ord(ch) <= 0x09FF)
    if dev_count >= 5:
        feats["__has_devanagari__"] = 1
    if ben_count >= 5:
        feats["__has_bengali__"] = 1
    if dev_count < 5 and ben_count < 5:
        feats["__latin_only__"] = 1

    return feats


def _softmax(logits: Sequence[float]) -> List[float]:
    m = max(logits)
    exps = [math.exp(v - m) for v in logits]
    total = sum(exps) or 1.0
    return [e / total for e in exps]


class TfidfVectorizerLite:
    """Pure-Python sublinear TF-IDF vectorizer with L2 normalization."""

    def __init__(self, min_df: int = 2) -> None:
        self.min_df = min_df
        self.idf: Dict[str, float] = {}

    def fit(self, docs: Sequence[str]) -> "TfidfVectorizerLite":
        n_docs = len(docs)
        df: Counter[str] = Counter()
        for doc in docs:
            feats = extract_features(doc)
            for feat in feats:
                df[feat] += 1

        self.idf = {}
        for feat, count in df.items():
            # Keep all unigrams appearing >= 1 time (or >= min_df for n-grams)
            threshold = 1 if feat.startswith("w:") or feat.startswith("__") else self.min_df
            if count >= threshold:
                self.idf[feat] = math.log((n_docs + 1.0) / (count + 1.0)) + 1.0
        return self

    def transform_one(self, doc: str) -> Dict[str, float]:
        feats = extract_features(doc)
        vec: Dict[str, float] = {}
        norm_sq = 0.0
        for feat, tf in feats.items():
            idf_val = self.idf.get(feat)
            if idf_val is None:
                continue
            val = (1.0 + math.log(tf)) * idf_val
            vec[feat] = val
            norm_sq += val * val

        if norm_sq > 0.0:
            inv_norm = 1.0 / math.sqrt(norm_sq)
            for feat in vec:
                vec[feat] *= inv_norm
        return vec

    def transform(self, docs: Sequence[str]) -> List[Dict[str, float]]:
        return [self.transform_one(d) for d in docs]

    def to_dict(self) -> dict:
        return {"min_df": self.min_df, "idf": self.idf}

    @classmethod
    def from_dict(cls, data: dict) -> "TfidfVectorizerLite":
        vec = cls(min_df=int(data.get("min_df", 2)))
        vec.idf = {str(k): float(v) for k, v in data["idf"].items()}
        return vec


class SparseSoftmaxClassifier:
    """L2-regularized Multinomial Logistic Regression trained on sparse TF-IDF dicts."""

    def __init__(
        self,
        classes: Optional[List[str]] = None,
        lr: float = 0.35,
        l2_reg: float = 1e-4,
        epochs: int = 80,
        seed: int = 42,
    ) -> None:
        self.classes: List[str] = classes or []
        self.lr = lr
        self.l2_reg = l2_reg
        self.epochs = epochs
        self.seed = seed
        self.weights: List[Dict[str, float]] = []
        self.biases: List[float] = []

    def fit(self, X: Sequence[Dict[str, float]], y: Sequence[str]) -> "SparseSoftmaxClassifier":
        if not self.classes:
            self.classes = sorted(set(y))
        class_to_idx = {c: i for i, c in enumerate(self.classes)}
        k = len(self.classes)

        self.weights = [{} for _ in range(k)]
        self.biases = [0.0 for _ in range(k)]

        # Precompute item lists once for fast inner-loop iteration
        doc_items = [list(x_i.items()) for x_i in X]
        targets = [class_to_idx[label] for label in y]
        indices = list(range(len(X)))
        rng = random.Random(self.seed)

        for epoch in range(self.epochs):
            rng.shuffle(indices)
            step_lr = self.lr / (1.0 + 0.04 * epoch)
            decay = 1.0 - step_lr * self.l2_reg
            for idx in indices:
                items = doc_items[idx]
                target = targets[idx]

                logits = list(self.biases)
                for c in range(k):
                    w_c = self.weights[c]
                    s = logits[c]
                    for feat, val in items:
                        w = w_c.get(feat)
                        if w is not None:
                            s += w * val
                    logits[c] = s

                probs = _softmax(logits)

                for c in range(k):
                    err = probs[c] - (1.0 if c == target else 0.0)
                    self.biases[c] -= step_lr * err
                    w_c = self.weights[c]
                    lr_err = step_lr * err
                    for feat, val in items:
                        prev = w_c.get(feat, 0.0)
                        w_c[feat] = prev * decay - lr_err * val

        # Prune near-zero weights for compact JSON serialization
        self.weights = [
            {feat: round(w, 6) for feat, w in w_map.items() if abs(w) > 1e-4}
            for w_map in self.weights
        ]
        self.biases = [round(b, 6) for b in self.biases]
        return self

    def predict_proba(self, x: Dict[str, float]) -> Dict[str, float]:
        k = len(self.classes)
        logits = list(self.biases)
        for feat, val in x.items():
            for c in range(k):
                w = self.weights[c].get(feat)
                if w is not None:
                    logits[c] += w * val
        probs = _softmax(logits)
        return {self.classes[c]: probs[c] for c in range(k)}

    def predict(self, x: Dict[str, float]) -> Tuple[str, float]:
        proba = self.predict_proba(x)
        best_cls, best_prob = max(proba.items(), key=lambda kv: kv[1])
        return best_cls, float(best_prob)

    def to_dict(self) -> dict:
        return {
            "classes": self.classes,
            "weights": self.weights,
            "biases": self.biases,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SparseSoftmaxClassifier":
        obj = cls(classes=list(data["classes"]))
        obj.weights = [{str(k): float(v) for k, v in w.items()} for w in data["weights"]]
        obj.biases = [float(b) for b in data["biases"]]
        return obj


@dataclass
class MLPrediction:
    detected_language: str
    language_confidence: float
    category: str
    category_confidence: float
    urgency: str
    urgency_confidence: float
    matched_feature_count: int
    overall_confidence: float


class MultilingualTicketMLModel:
    """Trained 3-head TF-IDF + Softmax Logistic Regression model bundle."""

    def __init__(
        self,
        vectorizer: TfidfVectorizerLite,
        language_clf: SparseSoftmaxClassifier,
        category_clf: SparseSoftmaxClassifier,
        urgency_clf: SparseSoftmaxClassifier,
        metadata: Optional[dict] = None,
    ) -> None:
        self.vectorizer = vectorizer
        self.language_clf = language_clf
        self.category_clf = category_clf
        self.urgency_clf = urgency_clf
        self.metadata = metadata or {}

    def predict(self, subject: str, body: str) -> MLPrediction:
        combined = f"{subject.strip()}\n{body.strip()}".strip()
        x = self.vectorizer.transform_one(combined)

        lang, lang_prob = self.language_clf.predict(x)
        cat, cat_prob = self.category_clf.predict(x)
        urg, urg_prob = self.urgency_clf.predict(x)

        # Count informative non-script lexical features matched in vocabulary
        matched_lex = sum(1 for k in x if k.startswith("w:") or k.startswith("b:"))

        # Penalize confidence on ultra-short, empty, or out-of-vocabulary inputs
        # so vague tickets (e.g., "help" / "check this") safely go to Triage
        if len(combined) < 15 or matched_lex < 2:
            overall = min(0.58, (0.60 * cat_prob) + (0.25 * urg_prob) + (0.15 * lang_prob))
        elif matched_lex < 4:
            overall = min(0.72, (0.65 * cat_prob) + (0.20 * urg_prob) + (0.15 * lang_prob))
        else:
            overall = (0.65 * cat_prob) + (0.20 * urg_prob) + (0.15 * lang_prob)

        return MLPrediction(
            detected_language=lang,
            language_confidence=round(lang_prob, 4),
            category=cat,
            category_confidence=round(cat_prob, 4),
            urgency=urg,
            urgency_confidence=round(urg_prob, 4),
            matched_feature_count=matched_lex,
            overall_confidence=round(min(0.99, max(0.20, overall)), 2),
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "metadata": self.metadata,
            "vectorizer": self.vectorizer.to_dict(),
            "language_clf": self.language_clf.to_dict(),
            "category_clf": self.category_clf.to_dict(),
            "urgency_clf": self.urgency_clf.to_dict(),
        }
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "MultilingualTicketMLModel":
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            vectorizer=TfidfVectorizerLite.from_dict(data["vectorizer"]),
            language_clf=SparseSoftmaxClassifier.from_dict(data["language_clf"]),
            category_clf=SparseSoftmaxClassifier.from_dict(data["category_clf"]),
            urgency_clf=SparseSoftmaxClassifier.from_dict(data["urgency_clf"]),
            metadata=data.get("metadata", {}),
        )


@lru_cache(maxsize=2)
def _load_cached_model(path_str: str, mtime_ns: int) -> MultilingualTicketMLModel:
    return MultilingualTicketMLModel.load(Path(path_str))


def get_trained_ml_model() -> Optional[MultilingualTicketMLModel]:
    """Load the trained ML model artifact if it exists, auto-reloading if retrained."""
    settings = get_settings()
    model_path = settings.resolved_ml_model_path
    if not model_path.exists():
        return None
    stat = model_path.stat()
    return _load_cached_model(str(model_path), stat.st_mtime_ns)
