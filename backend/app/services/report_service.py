from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import REPO_ROOT
from app.models import Correction, Ticket
from app.schemas import (
    CategoryUrgencyItem,
    LanguageAccuracyItem,
    LanguageVolumeItem,
    ReportsSummaryResponse,
)
from app.services.ticket_service import _compute_sla_status, _normalize_timestamp

ACCURACY_REPORT_PATH = REPO_ROOT / "data" / "accuracy_report.json"
ML_TRAINING_REPORT_PATH = REPO_ROOT / "data" / "ml_training_report.json"

LANGUAGE_ORDER = ["en", "hi", "bn", "hinglish", "banglish"]
CATEGORY_ORDER = ["billing", "technical", "security_incident", "account", "other"]
URGENCY_ORDER = ["low", "medium", "high", "critical"]

LANG_ALIASES = {
    "english": "en",
    "hindi": "hi",
    "bangla": "bn",
    "bengali": "bn",
}


def _norm_lang(lang: Optional[str]) -> str:
    if not lang:
        return "unclassified"
    key = lang.strip().lower()
    return LANG_ALIASES.get(key, key)


def _load_benchmark_report() -> Optional[dict]:
    if not ACCURACY_REPORT_PATH.exists():
        return None
    try:
        report = json.loads(ACCURACY_REPORT_PATH.read_text(encoding="utf-8"))
        if ML_TRAINING_REPORT_PATH.exists():
            ml_meta = json.loads(ML_TRAINING_REPORT_PATH.read_text(encoding="utf-8"))
            report["five_fold_cv_macro"] = ml_meta.get("five_fold_cv_macro")
            report["five_fold_cv_per_language"] = ml_meta.get("five_fold_cv_per_language")
            report["ml_algorithm"] = ml_meta.get("algorithm")
        return report
    except Exception:
        return None


def build_reports_summary(db: Session) -> ReportsSummaryResponse:
    """Aggregate live workspace KPIs, language/category volume, and routing accuracy."""
    tickets = list(db.scalars(select(Ticket)).all())
    corrections = list(
        db.scalars(
            select(Correction).where(Correction.field_changed.in_(["queue", "category"]))
        ).all()
    )

    total_tickets = len(tickets)
    status_counts = Counter(t.status for t in tickets)
    sla_breached_count = sum(1 for t in tickets if _compute_sla_status(t)[1])

    response_minutes: List[float] = []
    for t in tickets:
        if t.first_responded_at is not None:
            created = _normalize_timestamp(t.created_at)
            responded = _normalize_timestamp(t.first_responded_at)
            diff_min = max(0.0, (responded - created).total_seconds() / 60.0)
            response_minutes.append(diff_min)

    avg_first_response_minutes = (
        round(sum(response_minutes) / len(response_minutes), 1)
        if response_minutes
        else None
    )

    corrected_ticket_ids = {c.ticket_id for c in corrections}
    classified_tickets = [t for t in tickets if t.category is not None]
    classified_ids = {t.id for t in classified_tickets}
    corrected_classified_ids = corrected_ticket_ids & classified_ids

    classified_count = len(classified_tickets)
    corrected_count = len(corrected_classified_ids)
    overall_routing_accuracy_pct = (
        round(((classified_count - corrected_count) / classified_count) * 100.0, 1)
        if classified_count > 0
        else None
    )

    # Volume by language & script
    lang_counts: Counter[str] = Counter()
    lang_scripts: Dict[str, Counter[str]] = defaultdict(Counter)
    for t in tickets:
        lang_key = _norm_lang(t.detected_language)
        lang_counts[lang_key] += 1
        lang_scripts[lang_key][t.detected_script or "unknown"] += 1

    extra_langs = [k for k in lang_counts if k not in LANGUAGE_ORDER]
    volume_by_language = [
        LanguageVolumeItem(
            language=lang,
            count=lang_counts[lang],
            scripts=dict(lang_scripts[lang]),
        )
        for lang in (LANGUAGE_ORDER + extra_langs)
        if lang in LANGUAGE_ORDER or lang_counts[lang] > 0
    ]

    # Volume by category & urgency
    cat_urg_matrix: Dict[str, Counter[str]] = defaultdict(Counter)
    urgency_totals: Counter[str] = Counter()
    for t in tickets:
        cat_key = t.category or "unclassified"
        urg_key = t.urgency or "unclassified"
        cat_urg_matrix[cat_key][urg_key] += 1
        if urg_key in URGENCY_ORDER:
            urgency_totals[urg_key] += 1

    extra_cats = [k for k in cat_urg_matrix if k not in CATEGORY_ORDER]
    volume_by_category = [
        CategoryUrgencyItem(
            category=cat,
            count=sum(cat_urg_matrix[cat].values()),
            low=cat_urg_matrix[cat]["low"],
            medium=cat_urg_matrix[cat]["medium"],
            high=cat_urg_matrix[cat]["high"],
            critical=cat_urg_matrix[cat]["critical"],
        )
        for cat in (CATEGORY_ORDER + extra_cats)
        if cat in CATEGORY_ORDER or sum(cat_urg_matrix[cat].values()) > 0
    ]

    # Per-language routing accuracy
    tickets_by_lang: Dict[str, List[Ticket]] = defaultdict(list)
    for t in classified_tickets:
        tickets_by_lang[_norm_lang(t.detected_language)].append(t)

    per_language_accuracy: List[LanguageAccuracyItem] = []
    for lang in LANGUAGE_ORDER:
        lang_tix = tickets_by_lang.get(lang, [])
        n_tix = len(lang_tix)
        n_corr = sum(1 for t in lang_tix if t.id in corrected_ticket_ids)
        acc = round(((n_tix - n_corr) / n_tix) * 100.0, 1) if n_tix > 0 else None
        per_language_accuracy.append(
            LanguageAccuracyItem(
                language=lang,
                total_tickets=n_tix,
                corrected_tickets=n_corr,
                accuracy_pct=acc,
            )
        )

    return ReportsSummaryResponse(
        total_tickets=total_tickets,
        open_count=status_counts["open"],
        in_progress_count=status_counts["in_progress"],
        waiting_count=status_counts["waiting"],
        resolved_count=status_counts["resolved"],
        sla_breached_count=sla_breached_count,
        avg_first_response_minutes=avg_first_response_minutes,
        overall_routing_accuracy_pct=overall_routing_accuracy_pct,
        classified_tickets_count=classified_count,
        corrected_routing_count=corrected_count,
        volume_by_language=volume_by_language,
        volume_by_category=volume_by_category,
        volume_by_urgency={u: urgency_totals[u] for u in URGENCY_ORDER},
        per_language_accuracy=per_language_accuracy,
        benchmark_report=_load_benchmark_report(),
    )
