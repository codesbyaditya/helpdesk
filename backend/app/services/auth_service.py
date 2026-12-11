from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Queue, User

_bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        algorithm, salt, hex_digest = stored_hash.split("$", 2)
        if algorithm != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000
        )
        return hmac.compare_digest(dk.hex(), hex_digest)
    except ValueError:
        return False


def is_allowed_staff_email(email: str) -> bool:
    """Ensure the email belongs to the configured Cehpoint staff domain."""
    settings = get_settings()
    allowed_domain = settings.allowed_staff_domain.strip().lstrip("@").lower()
    normalized = email.strip().lower()
    return "@" in normalized and normalized.rsplit("@", 1)[1] == allowed_domain


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(user: User) -> tuple[str, int]:
    """Create a signed HS256 JWT for an authenticated staff user."""
    settings = get_settings()
    expires_seconds = settings.auth_token_expire_minutes * 60
    now = int(time.time())

    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "iat": now,
        "exp": now + expires_seconds,
    }

    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")

    sig = hmac.new(
        settings.auth_secret_key.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}", expires_seconds


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify signature and expiration of an HS256 JWT token."""
    settings = get_settings()
    try:
        header_b64, payload_b64, sig_b64 = token.split(".", 2)
    except ValueError:
        return None

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(
        settings.auth_secret_key.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()

    try:
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception:
        return None

    exp = payload.get("exp")
    if not isinstance(exp, int) or exp < int(time.time()):
        return None
    return payload


def ensure_default_users(db: Session) -> None:
    """Seed default Cehpoint Admin and Agent accounts if the users table is empty."""
    user_count = db.scalar(select(func.count(User.id))) or 0
    if user_count > 0:
        return

    triage_queue = db.scalar(select(Queue).where(Queue.name == "Triage"))
    triage_id = triage_queue.id if triage_queue else None

    defaults = [
        User(
            name="Cehpoint Admin",
            email="admin@cehpoint.co.in",
            password_hash=hash_password("Admin@123"),
            role="admin",
            assigned_queue_id=None,
        ),
        User(
            name="Cehpoint Support Agent",
            email="agent@cehpoint.co.in",
            password_hash=hash_password("Agent@123"),
            role="agent",
            assigned_queue_id=triage_id,
        ),
    ]
    db.add_all(defaults)
    db.commit()


def authenticate_staff_user(db: Session, email: str, password: str) -> User:
    """Validate domain, look up staff user, and verify password."""
    settings = get_settings()
    normalized_email = email.strip().lower()

    if not is_allowed_staff_email(normalized_email):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Staff login is restricted to @{settings.allowed_staff_domain} email addresses.",
        )

    user = db.scalar(select(User).where(func.lower(User.email) == normalized_email))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_current_staff_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency that enforces authenticated Cehpoint staff access."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    if payload is None or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or not is_allowed_staff_email(user.email):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Staff account not found or unauthorized.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def require_admin_user(
    current_user: User = Depends(get_current_staff_user),
) -> User:
    """Restrict access to staff users with the admin role."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role required for this operation.",
        )
    return current_user
