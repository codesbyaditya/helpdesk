from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import uuid4

from fastapi import HTTPException, status as http_status
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.models import Correction, Message, Queue, Ticket, User
from app.schemas import (
    CorrectionResponse,
    MessageResponse,
    PublicMessageResponse,
    PublicTicketTrackResponse,
    QueueResponse,
    TicketClassifyRouteRequest,
    TicketCreateRequest,
    TicketDetailResponse,
    TicketImportRequest,
    TicketMessageCreateRequest,
    TicketSummaryResponse,
)
from app.services.classifier import classify_ticket
from app.services.router import resolve_target_queue

DEFAULT_QUEUES = [
    ("Triage", "Incoming unclassified or low-confidence tickets awaiting review"),
    ("General", "General inquiries, onboarding questions, and miscellaneous requests"),
    ("Billing", "Payments, UPI/card failures, invoices, GST, and subscription billing"),
    ("Technical", "API errors, product bugs, latency, and integration troubleshooting"),
    ("Security", "Account compromises, suspicious logins, phishing, and security incidents"),
    ("Account", "Login access, 2FA/OTP issues, role permissions, and profile updates"),
]


def ensure_default_queues(db: Session) -> List[Queue]:
    """Idempotently seed the standard Cehpoint support queues."""
    existing = {
        q.name: q for q in db.scalars(select(Queue)).all()
    }
    created_any = False
    for name, description in DEFAULT_QUEUES:
        if name not in existing:
            queue = Queue(name=name, description=description)
            db.add(queue)
            created_any = True
    if created_any:
        db.commit()

    return list(db.scalars(select(Queue).order_by(Queue.id.asc())).all())


def get_default_queue(db: Session) -> Queue:
    """Fetch the configured default queue, seeding defaults if needed."""
    settings = get_settings()
    queue = db.scalar(select(Queue).where(Queue.name == settings.default_queue))
    if queue is None:
        ensure_default_queues(db)
        queue = db.scalar(select(Queue).where(Queue.name == settings.default_queue))
    if queue is None:
        queue = db.scalar(select(Queue).order_by(Queue.id.asc()))
    if queue is None:
        raise RuntimeError("No queues available in database.")
    return queue


def compute_sla_due_at(
    urgency: Optional[str], created_at: Optional[datetime] = None
) -> Optional[datetime]:
    """Calculate SLA deadline from settings.json for a given urgency level."""
    if not urgency:
        return None
    settings = get_settings()
    minutes = settings.sla_minutes.get(urgency.lower())
    if minutes is None:
        return None
    base = created_at or datetime.now(timezone.utc)
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    return base + timedelta(minutes=minutes)


def _normalize_timestamp(ts: Optional[datetime]) -> datetime:
    if ts is None:
        return datetime.now(timezone.utc)
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def _create_ticket_record(
    db: Session,
    *,
    customer_name: str,
    customer_email: str,
    subject: str,
    body: str,
    created_at: Optional[datetime] = None,
    queue_id: Optional[int] = None,
    detected_language: Optional[str] = None,
    detected_script: Optional[str] = None,
    category: Optional[str] = None,
    urgency: Optional[str] = None,
    confidence_score: Optional[float] = None,
    status: str = "open",
) -> Ticket:
    settings = get_settings()
    timestamp = _normalize_timestamp(created_at)

    if queue_id is None:
        queue = get_default_queue(db)
        resolved_queue_id = queue.id
    else:
        resolved_queue_id = queue_id

    sla_due_at = compute_sla_due_at(urgency, timestamp)

    ticket = Ticket(
        ticket_number=f"TEMP-{uuid4().hex[:16]}",
        customer_name=customer_name,
        customer_email=str(customer_email),
        subject=subject,
        detected_language=detected_language,
        detected_script=detected_script,
        category=category,
        urgency=urgency,
        confidence_score=confidence_score,
        status=status,
        queue_id=resolved_queue_id,
        sla_due_at=sla_due_at,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(ticket)
    db.flush()

    numeric_part = settings.ticket_start_number + ticket.id - 1
    ticket.ticket_number = f"{settings.ticket_prefix}-{numeric_part}"

    initial_message = Message(
        ticket_id=ticket.id,
        sender_type="customer",
        is_internal_note=False,
        body=body,
        created_at=timestamp,
    )
    db.add(initial_message)
    db.commit()
    db.refresh(ticket)
    return ticket


def _ingest_classified_ticket(
    db: Session,
    *,
    customer_name: str,
    customer_email: str,
    subject: str,
    body: str,
    created_at: Optional[datetime] = None,
) -> TicketDetailResponse:
    """Classify incoming ticket, evaluate routing rules/triage, and compute SLA."""
    settings = get_settings()
    classification = classify_ticket(subject, body)
    decision = resolve_target_queue(
        db,
        category=classification.category,
        urgency=classification.urgency,
        detected_language=classification.detected_language,
        confidence_score=classification.confidence_score,
    )

    ticket = _create_ticket_record(
        db,
        customer_name=customer_name,
        customer_email=customer_email,
        subject=subject,
        body=body,
        created_at=created_at,
        queue_id=decision.queue.id,
        detected_language=classification.detected_language,
        detected_script=classification.detected_script,
        category=classification.category,
        urgency=classification.urgency,
        confidence_score=classification.confidence_score,
    )

    conf_pct = round(classification.confidence_score * 100)
    thresh_pct = round(settings.confidence_threshold * 100)
    if decision.reason == "low_confidence_triage":
        audit_note = (
            f"Auto-classified ({classification.detected_language}/{classification.detected_script}): "
            f"category={classification.category}, urgency={classification.urgency}, "
            f"confidence={conf_pct}% (< {thresh_pct}% threshold). Routed to Triage."
        )
    else:
        audit_note = (
            f"Auto-classified ({classification.detected_language}/{classification.detected_script}): "
            f"category={classification.category}, urgency={classification.urgency}, "
            f"confidence={conf_pct}%. Routed to {decision.queue.name}."
        )

    db.add(
        Message(
            ticket_id=ticket.id,
            sender_type="system",
            is_internal_note=True,
            body=audit_note,
            created_at=ticket.created_at,
        )
    )
    db.commit()
    db.expire_all()
    return get_ticket_detail(db, ticket.id)


def create_public_ticket(db: Session, payload: TicketCreateRequest) -> TicketDetailResponse:
    """Create, classify, and route a ticket from the public /submit portal."""
    return _ingest_classified_ticket(
        db,
        customer_name=payload.customer_name,
        customer_email=str(payload.customer_email),
        subject=payload.subject,
        body=payload.body,
    )


def import_email_ticket(db: Session, payload: TicketImportRequest) -> TicketDetailResponse:
    """Create, classify, and route a ticket from an email-style JSON payload."""
    return _ingest_classified_ticket(
        db,
        customer_name=payload.from_name,
        customer_email=str(payload.from_email),
        subject=payload.subject,
        body=payload.body,
        created_at=payload.timestamp,
    )


def list_queues_with_counts(db: Session) -> List[QueueResponse]:
    """Return all queues with total and open ticket counts."""
    ensure_default_queues(db)

    open_case = case((Ticket.status != "resolved", 1), else_=0)
    stmt = (
        select(
            Queue.id,
            Queue.name,
            Queue.description,
            func.count(Ticket.id).label("ticket_count"),
            func.coalesce(func.sum(open_case), 0).label("open_count"),
        )
        .outerjoin(Ticket, Ticket.queue_id == Queue.id)
        .group_by(Queue.id)
        .order_by(Queue.id.asc())
    )
    rows = db.execute(stmt).all()
    return [
        QueueResponse(
            id=row.id,
            name=row.name,
            description=row.description,
            ticket_count=int(row.ticket_count or 0),
            open_count=int(row.open_count or 0),
        )
        for row in rows
    ]


def _compute_sla_status(ticket: Ticket) -> tuple[Optional[int], bool]:
    """Return (sla_remaining_seconds, sla_breached) handling UTC/naive SQLite timestamps."""
    if ticket.sla_due_at is None:
        return None, False

    due = _normalize_timestamp(ticket.sla_due_at)
    if ticket.status == "resolved":
        ref_time = _normalize_timestamp(ticket.resolved_at or ticket.updated_at)
        remaining = int((due - ref_time).total_seconds())
        return remaining, remaining < 0

    now = datetime.now(timezone.utc)
    remaining = int((due - now).total_seconds())
    return remaining, remaining < 0


def _to_summary(ticket: Ticket) -> TicketSummaryResponse:
    messages = ticket.messages or []
    public_msgs = [m for m in messages if m.sender_type != "system" and not m.is_internal_note]
    preview_source = public_msgs[-1] if public_msgs else (messages[-1] if messages else None)
    preview = None
    if preview_source:
        raw = preview_source.body.strip().replace("\n", " ")
        preview = raw[:140] + ("..." if len(raw) > 140 else "")

    sla_remaining_seconds, sla_breached = _compute_sla_status(ticket)

    return TicketSummaryResponse(
        id=ticket.id,
        ticket_number=ticket.ticket_number,
        customer_name=ticket.customer_name,
        customer_email=ticket.customer_email,
        subject=ticket.subject,
        detected_language=ticket.detected_language,
        detected_script=ticket.detected_script,
        category=ticket.category,
        urgency=ticket.urgency,
        confidence_score=ticket.confidence_score,
        status=ticket.status,
        queue_id=ticket.queue_id,
        queue_name=ticket.queue.name if ticket.queue else "",
        sla_due_at=ticket.sla_due_at,
        sla_remaining_seconds=sla_remaining_seconds,
        sla_breached=sla_breached,
        first_responded_at=ticket.first_responded_at,
        resolved_at=ticket.resolved_at,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        message_count=len(messages),
        latest_message_preview=preview,
    )


def list_tickets(
    db: Session,
    *,
    queue_id: Optional[int] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 200,
) -> List[TicketSummaryResponse]:
    """List tickets filtered by optional queue_id, status, or search term."""
    stmt = (
        select(Ticket)
        .options(joinedload(Ticket.queue), joinedload(Ticket.messages))
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
    )
    if queue_id is not None:
        stmt = stmt.where(Ticket.queue_id == queue_id)
    if status:
        stmt = stmt.where(Ticket.status == status)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Ticket.ticket_number.ilike(pattern),
                Ticket.subject.ilike(pattern),
                Ticket.customer_name.ilike(pattern),
                Ticket.customer_email.ilike(pattern),
            )
        )
    stmt = stmt.limit(limit)
    tickets = db.scalars(stmt).unique().all()
    return [_to_summary(ticket) for ticket in tickets]


def get_ticket_model_by_ref(db: Session, ticket_ref: int | str) -> Optional[Ticket]:
    """Fetch ORM Ticket by numeric ID or CEH-XXXX ticket_number."""
    stmt = select(Ticket).options(
        joinedload(Ticket.queue),
        joinedload(Ticket.messages),
        joinedload(Ticket.corrections),
    )
    if isinstance(ticket_ref, int) or (isinstance(ticket_ref, str) and ticket_ref.isdigit()):
        stmt = stmt.where(Ticket.id == int(ticket_ref))
    else:
        stmt = stmt.where(Ticket.ticket_number == str(ticket_ref).upper())

    return db.scalars(stmt).unique().first()


def _require_ticket(db: Session, ticket_ref: int | str) -> Ticket:
    ticket = get_ticket_model_by_ref(db, ticket_ref)
    if ticket is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_ref}' not found.",
        )
    return ticket


def get_ticket_detail(db: Session, ticket_ref: int | str) -> Optional[TicketDetailResponse]:
    """Fetch a single ticket with messages and corrections by numeric ID or CEH-XXXX number."""
    ticket = get_ticket_model_by_ref(db, ticket_ref)
    if ticket is None:
        return None

    summary = _to_summary(ticket)
    return TicketDetailResponse(
        **summary.model_dump(),
        messages=[MessageResponse.model_validate(m) for m in ticket.messages],
        corrections=[CorrectionResponse.model_validate(c) for c in ticket.corrections],
    )


def classify_and_route_ticket(
    db: Session,
    ticket_ref: int | str,
    payload: TicketClassifyRouteRequest,
    agent_user: User,
) -> TicketDetailResponse:
    """Apply agent category/urgency/queue overrides with correction & message audit logging."""
    ticket = _require_ticket(db, ticket_ref)

    now = datetime.now(timezone.utc)
    changes: List[tuple[str, str, str]] = []

    if payload.category is not None and payload.category != ticket.category:
        old_val = ticket.category or "unassigned"
        ticket.category = payload.category
        changes.append(("category", old_val, payload.category))

    if payload.urgency is not None and payload.urgency != ticket.urgency:
        old_val = ticket.urgency or "unassigned"
        ticket.urgency = payload.urgency
        ticket.sla_due_at = compute_sla_due_at(payload.urgency, ticket.created_at)
        changes.append(("urgency", old_val, payload.urgency))

    if payload.queue_id is not None and payload.queue_id != ticket.queue_id:
        target_queue = db.scalar(select(Queue).where(Queue.id == payload.queue_id))
        if target_queue is None:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail=f"Queue id {payload.queue_id} not found.",
            )
        old_queue_name = ticket.queue.name if ticket.queue else str(ticket.queue_id)
        ticket.queue_id = target_queue.id
        changes.append(("queue", old_queue_name, target_queue.name))

    if changes:
        ticket.updated_at = now
        for field_changed, old_val, new_val in changes:
            db.add(
                Correction(
                    ticket_id=ticket.id,
                    agent_id=agent_user.id,
                    field_changed=field_changed,
                    old_value=old_val,
                    new_value=new_val,
                    created_at=now,
                )
            )
            db.add(
                Message(
                    ticket_id=ticket.id,
                    sender_type="system",
                    is_internal_note=True,
                    body=f"Agent {agent_user.name} changed {field_changed} from {old_val} to {new_val}",
                    created_at=now,
                )
            )
        db.commit()
        db.expire_all()

    return get_ticket_detail(db, ticket.id)


def add_staff_message(
    db: Session,
    ticket_ref: int | str,
    payload: TicketMessageCreateRequest,
    agent_user: User,
) -> TicketDetailResponse:
    """Post a public reply or private internal note from an authenticated staff member."""
    ticket = _require_ticket(db, ticket_ref)
    now = datetime.now(timezone.utc)

    db.add(
        Message(
            ticket_id=ticket.id,
            sender_type="agent",
            is_internal_note=payload.is_internal_note,
            body=payload.body,
            created_at=now,
        )
    )
    if not payload.is_internal_note and ticket.first_responded_at is None:
        ticket.first_responded_at = now
    ticket.updated_at = now

    db.commit()
    db.expire_all()
    return get_ticket_detail(db, ticket.id)


def update_ticket_status(
    db: Session,
    ticket_ref: int | str,
    new_status: str,
    agent_user: User,
) -> TicketDetailResponse:
    """Update ticket status, logging an internal system audit entry and resolved_at."""
    ticket = _require_ticket(db, ticket_ref)
    old_status = ticket.status
    if new_status != old_status:
        now = datetime.now(timezone.utc)
        ticket.status = new_status
        ticket.updated_at = now
        if new_status == "resolved":
            if ticket.resolved_at is None:
                ticket.resolved_at = now
        elif old_status == "resolved":
            ticket.resolved_at = None

        db.add(
            Message(
                ticket_id=ticket.id,
                sender_type="system",
                is_internal_note=True,
                body=f"Agent {agent_user.name} changed status from {old_status} to {new_status}",
                created_at=now,
            )
        )
        db.commit()
        db.expire_all()

    return get_ticket_detail(db, ticket.id)


def track_public_ticket(
    db: Session, *, ticket_number: str, email: str
) -> Optional[PublicTicketTrackResponse]:
    """Return sanitized ticket details only when both ticket_number and customer_email match."""
    normalized_num = ticket_number.strip().upper()
    normalized_email = email.strip().lower()
    if not normalized_num or not normalized_email:
        return None

    stmt = (
        select(Ticket)
        .options(joinedload(Ticket.queue), joinedload(Ticket.messages))
        .where(
            Ticket.ticket_number == normalized_num,
            func.lower(Ticket.customer_email) == normalized_email,
        )
    )
    ticket = db.scalars(stmt).unique().first()
    if ticket is None:
        return None

    public_messages = [
        PublicMessageResponse.model_validate(m)
        for m in ticket.messages
        if not m.is_internal_note and m.sender_type != "system"
    ]
    return PublicTicketTrackResponse(
        ticket_number=ticket.ticket_number,
        customer_name=ticket.customer_name,
        customer_email=ticket.customer_email,
        subject=ticket.subject,
        status=ticket.status,
        queue_name=ticket.queue.name if ticket.queue else "",
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        messages=public_messages,
    )

