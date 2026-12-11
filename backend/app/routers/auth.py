from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, LoginResponse, StaffUserResponse
from app.services.auth_service import (
    authenticate_staff_user,
    create_access_token,
    get_current_staff_user,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    """Authenticate a Cehpoint staff member and issue a bearer JWT."""
    user = authenticate_staff_user(db, str(payload.email), payload.password)
    token, expires_in = create_access_token(user)
    return LoginResponse(
        access_token=token,
        expires_in=expires_in,
        user=StaffUserResponse.model_validate(user),
    )


@router.get("/me", response_model=StaffUserResponse)
def get_me(current_user: User = Depends(get_current_staff_user)) -> StaffUserResponse:
    """Return the currently authenticated Cehpoint staff member."""
    return StaffUserResponse.model_validate(current_user)
