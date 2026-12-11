from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import EmailStr
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import (
    DraftReplyResponse,
    PublicTicketTrackResponse,
    TicketClassifyRouteRequest,
    TicketCreateRequest,
    TicketDetailResponse,
    TicketImportRequest,
    TicketMessageCreateRequest,
    TicketStatusUpdateRequest,
    TicketSummaryResponse,
)
from app.services.auth_service import get_current_staff_user
from app.services.reply_drafter import generate_reply_draft
from app.services.ticket_service import (
    add_staff_message,
    classify_and_route_ticket,
    create_public_ticket,
    get_ticket_detail,
    get_ticket_model_by_ref,
    import_email_ticket,
    list_tickets,
    track_public_ticket,
    update_ticket_status,
)

router = APIRouter(prefix="/api/tickets", tags=["tickets"])


@router.post(
    "",
    response_model=TicketDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_ticket(
    payload: TicketCreateRequest, db: Session = Depends(get_db)
) -> TicketDetailResponse:
    """Public ticket submission endpoint."""
    return create_public_ticket(db, payload)


@router.get("/track", response_model=PublicTicketTrackResponse)
def track_ticket(
    ticket_number: str = Query(..., min_length=3, max_length=32),
    email: EmailStr = Query(...),
    db: Session = Depends(get_db),
) -> PublicTicketTrackResponse:
    """Public ticket tracker requiring exact ticket_number and customer_email match."""
    ticket = track_public_ticket(
        db,
        ticket_number=ticket_number,
        email=str(email),
    )
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matching ticket found for that ticket number and email address.",
        )
    return ticket


@router.post(
    "/import",
    response_model=TicketDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def import_ticket(
    payload: TicketImportRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_staff_user),
) -> TicketDetailResponse:
    """Import an email-formatted support ticket (Cehpoint staff only)."""
    return import_email_ticket(db, payload)


@router.get("", response_model=List[TicketSummaryResponse])
def get_tickets(
    queue_id: Optional[int] = Query(default=None, description="Filter by queue ID"),
    ticket_status: Optional[str] = Query(
        default=None, alias="status", description="Filter by ticket status"
    ),
    search: Optional[str] = Query(
        default=None, description="Search by ticket number, subject, or customer"
    ),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_staff_user),
) -> List[TicketSummaryResponse]:
    """List tickets ordered newest first (Cehpoint staff only)."""
    return list_tickets(
        db,
        queue_id=queue_id,
        status=ticket_status,
        search=search,
        limit=limit,
    )


@router.get("/{ticket_ref}", response_model=TicketDetailResponse)
def get_ticket(
    ticket_ref: str,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_staff_user),
) -> TicketDetailResponse:
    """Fetch a single ticket by numeric ID or CEH-XXXX number (Cehpoint staff only)."""
    ticket = get_ticket_detail(db, ticket_ref)
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_ref}' not found.",
        )
    return ticket


@router.patch("/{ticket_ref}/classify-route", response_model=TicketDetailResponse)
def override_classify_route(
    ticket_ref: str,
    payload: TicketClassifyRouteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_staff_user),
) -> TicketDetailResponse:
    """Allow Cehpoint staff to override category, urgency, or queue with correction tracking."""
    return classify_and_route_ticket(db, ticket_ref, payload, current_user)


@router.post(
    "/{ticket_ref}/messages",
    response_model=TicketDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_ticket_message(
    ticket_ref: str,
    payload: TicketMessageCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_staff_user),
) -> TicketDetailResponse:
    """Post a public agent reply or private internal note on a ticket."""
    return add_staff_message(db, ticket_ref, payload, current_user)


@router.patch("/{ticket_ref}/status", response_model=TicketDetailResponse)
def change_ticket_status(
    ticket_ref: str,
    payload: TicketStatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_staff_user),
) -> TicketDetailResponse:
    """Update ticket lifecycle status with audit logging and resolved_at tracking."""
    return update_ticket_status(db, ticket_ref, payload.status, current_user)


@router.post("/{ticket_ref}/draft-reply", response_model=DraftReplyResponse)
def draft_ticket_reply(
    ticket_ref: str,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_staff_user),
) -> DraftReplyResponse:
    """Generate an editable multilingual AI reply draft matching the ticket's language/script."""
    ticket = get_ticket_model_by_ref(db, ticket_ref)
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_ref}' not found.",
        )
    draft_text, language, source = generate_reply_draft(ticket)
    return DraftReplyResponse(draft=draft_text, language=language, source=source)
