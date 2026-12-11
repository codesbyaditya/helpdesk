from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import QueueResponse
from app.services.auth_service import get_current_staff_user
from app.services.ticket_service import list_queues_with_counts

router = APIRouter(prefix="/api/queues", tags=["queues"])


@router.get("", response_model=List[QueueResponse])
def get_queues(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_staff_user),
) -> List[QueueResponse]:
    """List all queues with total and open ticket counts (Cehpoint staff only)."""
    return list_queues_with_counts(db)
