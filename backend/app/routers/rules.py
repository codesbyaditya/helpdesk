from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings, update_confidence_threshold
from app.database import get_db
from app.models import Queue, RoutingRule, User
from app.schemas import (
    AdminSettingsResponse,
    AdminSettingsUpdateRequest,
    RoutingRuleCreateRequest,
    RoutingRuleReorderRequest,
    RoutingRuleResponse,
    RoutingRuleUpdateRequest,
)
from app.services.auth_service import require_admin_user
from app.services.router import ensure_default_routing_rules

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _to_rule_response(rule: RoutingRule) -> RoutingRuleResponse:
    return RoutingRuleResponse(
        id=rule.id,
        priority_order=rule.priority_order,
        condition_category=rule.condition_category or "any",
        condition_urgency=rule.condition_urgency or "any",
        condition_language=rule.condition_language or "any",
        target_queue_id=rule.target_queue_id,
        target_queue_name=rule.target_queue.name if rule.target_queue else "",
        is_active=rule.is_active,
    )


@router.get("/rules", response_model=List[RoutingRuleResponse])
def list_routing_rules(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin_user),
) -> List[RoutingRuleResponse]:
    """List all routing rules ordered by priority_order ascending."""
    ensure_default_routing_rules(db)
    rules = db.scalars(
        select(RoutingRule)
        .options(joinedload(RoutingRule.target_queue))
        .order_by(RoutingRule.priority_order.asc(), RoutingRule.id.asc())
    ).all()
    return [_to_rule_response(r) for r in rules]


@router.post(
    "/rules",
    response_model=RoutingRuleResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_routing_rule(
    payload: RoutingRuleCreateRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin_user),
) -> RoutingRuleResponse:
    """Create a new routing rule."""
    queue = db.scalar(select(Queue).where(Queue.id == payload.target_queue_id))
    if queue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Target queue id {payload.target_queue_id} not found.",
        )

    rule = RoutingRule(
        priority_order=payload.priority_order,
        condition_category=payload.condition_category,
        condition_urgency=payload.condition_urgency,
        condition_language=payload.condition_language,
        target_queue_id=queue.id,
        is_active=payload.is_active,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)

    rule = db.scalar(
        select(RoutingRule)
        .options(joinedload(RoutingRule.target_queue))
        .where(RoutingRule.id == rule.id)
    )
    return _to_rule_response(rule)


@router.post("/rules/reorder", response_model=List[RoutingRuleResponse])
def reorder_routing_rules(
    payload: RoutingRuleReorderRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin_user),
) -> List[RoutingRuleResponse]:
    """Reorder priority_order (10, 20, 30...) according to ordered_rule_ids."""
    rules_by_id = {
        r.id: r
        for r in db.scalars(
            select(RoutingRule).options(joinedload(RoutingRule.target_queue))
        ).all()
    }
    for idx, rule_id in enumerate(payload.ordered_rule_ids):
        rule = rules_by_id.get(rule_id)
        if rule is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Routing rule id {rule_id} not found.",
            )
        rule.priority_order = (idx + 1) * 10

    db.commit()
    ordered = db.scalars(
        select(RoutingRule)
        .options(joinedload(RoutingRule.target_queue))
        .order_by(RoutingRule.priority_order.asc(), RoutingRule.id.asc())
    ).all()
    return [_to_rule_response(r) for r in ordered]


@router.patch("/rules/{rule_id}", response_model=RoutingRuleResponse)
def update_routing_rule(
    rule_id: int,
    payload: RoutingRuleUpdateRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin_user),
) -> RoutingRuleResponse:
    """Update conditions, priority, target queue, or active flag of a routing rule."""
    rule = db.scalar(
        select(RoutingRule)
        .options(joinedload(RoutingRule.target_queue))
        .where(RoutingRule.id == rule_id)
    )
    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Routing rule id {rule_id} not found.",
        )

    if payload.target_queue_id is not None:
        queue = db.scalar(select(Queue).where(Queue.id == payload.target_queue_id))
        if queue is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Target queue id {payload.target_queue_id} not found.",
            )
        rule.target_queue_id = queue.id

    if payload.priority_order is not None:
        rule.priority_order = payload.priority_order
    if payload.condition_category is not None:
        rule.condition_category = payload.condition_category
    if payload.condition_urgency is not None:
        rule.condition_urgency = payload.condition_urgency
    if payload.condition_language is not None:
        rule.condition_language = payload.condition_language
    if payload.is_active is not None:
        rule.is_active = payload.is_active

    db.commit()
    rule = db.scalar(
        select(RoutingRule)
        .options(joinedload(RoutingRule.target_queue))
        .where(RoutingRule.id == rule_id)
    )
    return _to_rule_response(rule)


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_routing_rule(
    rule_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin_user),
) -> None:
    """Delete a routing rule."""
    rule = db.scalar(select(RoutingRule).where(RoutingRule.id == rule_id))
    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Routing rule id {rule_id} not found.",
        )
    db.delete(rule)
    db.commit()


@router.get("/settings", response_model=AdminSettingsResponse)
def get_admin_settings(
    _admin: User = Depends(require_admin_user),
) -> AdminSettingsResponse:
    """Return central classification/routing settings."""
    s = get_settings()
    return AdminSettingsResponse(
        confidence_threshold=s.confidence_threshold,
        default_queue=s.default_queue,
        sla_minutes=s.sla_minutes,
        llm_endpoint=s.llm_endpoint,
        llm_model=s.llm_model,
    )


@router.patch("/settings", response_model=AdminSettingsResponse)
def update_admin_settings(
    payload: AdminSettingsUpdateRequest,
    _admin: User = Depends(require_admin_user),
) -> AdminSettingsResponse:
    """Update confidence_threshold in settings.json."""
    s = update_confidence_threshold(payload.confidence_threshold)
    return AdminSettingsResponse(
        confidence_threshold=s.confidence_threshold,
        default_queue=s.default_queue,
        sla_minutes=s.sla_minutes,
        llm_endpoint=s.llm_endpoint,
        llm_model=s.llm_model,
    )
