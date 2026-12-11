from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.models import Queue, RoutingRule

LANGUAGE_ALIASES = {
    "english": "en",
    "hindi": "hi",
    "bangla": "bn",
    "bengali": "bn",
}


@dataclass
class RoutingDecision:
    queue: Queue
    reason: str  # "low_confidence_triage" | "routing_rule" | "fallback_general"
    matched_rule_id: Optional[int] = None


def _normalize_cond(value: Optional[str]) -> str:
    if value is None:
        return "any"
    cleaned = value.strip().lower()
    if not cleaned:
        return "any"
    return LANGUAGE_ALIASES.get(cleaned, cleaned)


def _matches_condition(rule_value: Optional[str], actual_value: Optional[str]) -> bool:
    cond = _normalize_cond(rule_value)
    if cond == "any":
        return True
    actual = _normalize_cond(actual_value)
    return cond == actual


def ensure_default_routing_rules(db: Session) -> None:
    """Idempotently seed default category-to-queue routing rules if empty."""
    existing_count = db.scalar(select(func.count(RoutingRule.id))) or 0
    if existing_count > 0:
        return

    queues = {q.name: q for q in db.scalars(select(Queue)).all()}
    if not queues:
        return

    defaults = [
        (10, "security_incident", "any", "any", "Security"),
        (20, "billing", "any", "any", "Billing"),
        (30, "technical", "any", "any", "Technical"),
        (40, "account", "any", "any", "Account"),
        (50, "other", "any", "any", "General"),
        (99, "any", "any", "any", "General"),
    ]
    for priority, cat, urg, lang, queue_name in defaults:
        target = queues.get(queue_name) or queues.get("General") or next(iter(queues.values()))
        db.add(
            RoutingRule(
                priority_order=priority,
                condition_category=cat,
                condition_urgency=urg,
                condition_language=lang,
                target_queue_id=target.id,
                is_active=True,
            )
        )
    db.commit()


def resolve_target_queue(
    db: Session,
    *,
    category: str,
    urgency: str,
    detected_language: str,
    confidence_score: float,
) -> RoutingDecision:
    """Evaluate confidence threshold and active routing_rules to choose target queue."""
    settings = get_settings()
    ensure_default_routing_rules(db)

    queues_by_name = {q.name: q for q in db.scalars(select(Queue)).all()}

    if confidence_score < settings.confidence_threshold:
        triage = queues_by_name.get("Triage") or next(iter(queues_by_name.values()))
        return RoutingDecision(
            queue=triage,
            reason="low_confidence_triage",
            matched_rule_id=None,
        )

    rules = db.scalars(
        select(RoutingRule)
        .options(joinedload(RoutingRule.target_queue))
        .where(RoutingRule.is_active.is_(True))
        .order_by(RoutingRule.priority_order.asc(), RoutingRule.id.asc())
    ).all()

    for rule in rules:
        if (
            _matches_condition(rule.condition_category, category)
            and _matches_condition(rule.condition_urgency, urgency)
            and _matches_condition(rule.condition_language, detected_language)
        ):
            return RoutingDecision(
                queue=rule.target_queue,
                reason="routing_rule",
                matched_rule_id=rule.id,
            )

    fallback = (
        queues_by_name.get("General")
        or queues_by_name.get("Triage")
        or next(iter(queues_by_name.values()))
    )
    return RoutingDecision(
        queue=fallback,
        reason="fallback_general",
        matched_rule_id=None,
    )
