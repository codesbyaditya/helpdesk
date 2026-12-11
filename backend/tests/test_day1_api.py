from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import create_app
from app.models import Message
from app.services.auth_service import ensure_default_users
from app.services.ticket_service import ensure_default_queues


@pytest.fixture()
def client_and_session(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    get_settings_fn = __import__("app.config", fromlist=["get_settings"]).get_settings
    get_settings_fn.cache_clear()
    db_file = tmp_path / "test_helpdesk.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    Base.metadata.create_all(bind=engine)
    with TestingSessionLocal() as db:
        ensure_default_queues(db)
        ensure_default_users(db)

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client, TestingSessionLocal

    engine.dispose()


@pytest.fixture()
def client(client_and_session):
    return client_and_session[0]


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_internal_endpoints_require_authentication(client: TestClient):
    assert client.get("/api/queues").status_code == 401
    assert client.get("/api/tickets").status_code == 401
    assert client.get("/api/tickets/CEH-1001").status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.post(
            "/api/tickets/import",
            json={
                "from_name": "Test User",
                "from_email": "test@example.com",
                "subject": "Test",
                "body": "Body",
            },
        ).status_code
        == 401
    )


def test_staff_auth_domain_and_roles(client: TestClient):
    # Non-cehpoint domain blocked
    bad_domain = client.post(
        "/api/auth/login",
        json={"email": "outsider@gmail.com", "password": "Password123"},
    )
    assert bad_domain.status_code == 403

    # Wrong password rejected
    bad_pw = client.post(
        "/api/auth/login",
        json={"email": "admin@cehpoint.co.in", "password": "wrong"},
    )
    assert bad_pw.status_code == 401

    # Valid Admin login
    admin_token = _login(client, "admin@cehpoint.co.in", "Admin@123")
    me_admin = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert me_admin.status_code == 200
    assert me_admin.json()["role"] == "admin"

    # Valid Agent login
    agent_token = _login(client, "agent@cehpoint.co.in", "Agent@123")
    me_agent = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {agent_token}"}
    )
    assert me_agent.status_code == 200
    assert me_agent.json()["role"] == "agent"


def test_public_submit_track_and_staff_workspace(client_and_session):
    client, SessionLocal = client_and_session

    # 1. Public submission without auth
    payload = {
        "customer_name": "Raghav Verma",
        "customer_email": "raghav@example.in",
        "subject": "bhai mera account hack ho gaya hai jaldi dekho",
        "body": "Kisi ne unknown device se login karke 2FA off kar diya hai.",
    }
    resp = client.post("/api/tickets", json=payload)
    assert resp.status_code == 201
    created = resp.json()
    assert created["ticket_number"] == "CEH-1001"
    assert created["queue_name"] == "Security"

    # Add an internal note directly in DB to verify public track hides it
    with SessionLocal() as db:
        db.add(
            Message(
                ticket_id=created["id"],
                sender_type="agent",
                is_internal_note=True,
                body="INTERNAL: Escalate to security lead.",
            )
        )
        db.commit()

    # 2. Public track succeeds with matching ticket_number + email (and hides internal notes)
    track_ok = client.get(
        "/api/tickets/track",
        params={"ticket_number": "ceh-1001", "email": "RAGHAV@example.in"},
    )
    assert track_ok.status_code == 200
    tracked = track_ok.json()
    assert tracked["ticket_number"] == "CEH-1001"
    assert len(tracked["messages"]) == 1
    assert "INTERNAL:" not in tracked["messages"][0]["body"]

    # 3. Public track rejects mismatched email
    track_wrong_email = client.get(
        "/api/tickets/track",
        params={"ticket_number": "CEH-1001", "email": "other@example.in"},
    )
    assert track_wrong_email.status_code == 404

    # 4. Staff workspace access with valid token sees ticket + internal note
    token = _login(client, "agent@cehpoint.co.in", "Agent@123")
    headers = {"Authorization": f"Bearer {token}"}

    queues = {q["name"]: q for q in client.get("/api/queues", headers=headers).json()}
    assert set(queues.keys()) == {
        "Triage",
        "General",
        "Billing",
        "Technical",
        "Security",
        "Account",
    }
    assert queues["Security"]["ticket_count"] == 1

    security_tickets = client.get(
        f"/api/tickets?queue_id={queues['Security']['id']}", headers=headers
    ).json()
    assert len(security_tickets) == 1
    assert security_tickets[0]["ticket_number"] == "CEH-1001"

    detail = client.get("/api/tickets/CEH-1001", headers=headers).json()
    assert len(detail["messages"]) == 3


def test_email_import_requires_staff_and_works(client: TestClient):
    token = _login(client, "admin@cehpoint.co.in", "Admin@123")
    payload = {
        "from_name": "সৌমিতা সেন",
        "from_email": "soumita@example.in",
        "subject": "amar payment katche kintu subscription active hoyni",
        "body": "সকালে UPI দিয়ে ২,৪৯৯ টাকা কেটে নিয়েছে কিন্তু প্ল্যান চালু হয়নি।",
        "timestamp": "2026-12-09T10:30:00Z",
    }
    resp = client.post(
        "/api/tickets/import",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["ticket_number"] == "CEH-1001"
    assert data["customer_name"] == "সৌমিতা সেন"
    assert data["created_at"].startswith("2026-12-09T10:30:00")


def test_synthetic_dataset_distribution():
    dataset_path = Path(__file__).resolve().parents[2] / "data" / "synthetic_tickets.json"
    assert dataset_path.exists(), "synthetic_tickets.json must exist"
    records = json.loads(dataset_path.read_text(encoding="utf-8"))
    assert len(records) == 600

    langs = Counter(r["language"] for r in records)
    cats = Counter(r["category"] for r in records)
    urgs = Counter(r["urgency"] for r in records)

    assert dict(langs) == {
        "english": 120,
        "hindi": 120,
        "bangla": 120,
        "hinglish": 120,
        "banglish": 120,
    }
    assert dict(cats) == {
        "billing": 120,
        "technical": 120,
        "security_incident": 120,
        "account": 120,
        "other": 120,
    }
    assert dict(urgs) == {
        "low": 150,
        "medium": 150,
        "high": 150,
        "critical": 150,
    }
