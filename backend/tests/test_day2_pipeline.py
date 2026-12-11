from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import create_app
from app.models import Correction
from app.services.auth_service import ensure_default_users
from app.services.classifier import classify_ticket
from app.services.router import ensure_default_routing_rules
from app.services.ticket_service import ensure_default_queues


@pytest.fixture()
def test_env(tmp_path: Path, monkeypatch):
    # Isolate settings.json so threshold updates in tests don't touch repo settings.json
    repo_settings = Path(__file__).resolve().parents[2] / "settings.json"
    temp_settings = tmp_path / "settings.json"
    shutil.copyfile(repo_settings, temp_settings)
    monkeypatch.setenv("CEHPOINT_SETTINGS_PATH", str(temp_settings))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    get_settings.cache_clear()

    db_file = tmp_path / "test_day2.db"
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
        ensure_default_routing_rules(db)

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestingSessionLocal

    engine.dispose()
    get_settings.cache_clear()


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_multilingual_classifier_all_five_languages():
    en = classify_ticket(
        "Charged twice for invoice INV-101",
        "My Visa card was debited twice for INR 2499. Please refund the extra charge.",
        allow_llm=False,
    )
    assert en.detected_language == "en"
    assert en.detected_script == "latin"
    assert en.category == "billing"
    assert en.confidence_score >= 0.75

    hi = classify_ticket(
        "मेरे खाते से दो बार पैसे कट गए",
        "UPI से पेमेंट करते समय INR 999 दो बार कट गए, कृपया रिफंड करें।",
        allow_llm=False,
    )
    assert hi.detected_language == "hi"
    assert hi.detected_script == "devanagari"
    assert hi.category == "billing"

    bn = classify_ticket(
        "আমার অ্যাকাউন্ট হ্যাক হয়ে গেছে",
        "অচেনা ডিভাইস থেকে লগইন হয়েছে, এখনই অ্যাকাউন্ট লক করুন!",
        allow_llm=False,
    )
    assert bn.detected_language == "bn"
    assert bn.detected_script == "bengali"
    assert bn.category == "security_incident"
    assert bn.urgency == "critical"

    hinglish = classify_ticket(
        "bhai mera account hack ho gaya hai jaldi dekho",
        "Kisi ne unknown device se login karke 2FA off kar diya hai turant lock karo.",
        allow_llm=False,
    )
    assert hinglish.detected_language == "hinglish"
    assert hinglish.detected_script == "latin"
    assert hinglish.category == "security_incident"
    assert hinglish.urgency == "critical"
    assert hinglish.confidence_score >= 0.75

    banglish = classify_ticket(
        "amar payment katche kintu subscription active hoyni",
        "Sokal e UPI diye INR 2499 pay korechi kintu workspace Free hoye geche.",
        allow_llm=False,
    )
    assert banglish.detected_language == "banglish"
    assert banglish.detected_script == "latin"
    assert banglish.category == "billing"
    assert banglish.confidence_score >= 0.75


def test_high_confidence_routing_vs_low_confidence_triage(test_env):
    client, _SessionLocal = test_env

    # High-confidence Hinglish security incident -> Security queue + SLA set
    high_resp = client.post(
        "/api/tickets",
        json={
            "customer_name": "Raghav Verma",
            "customer_email": "raghav@example.in",
            "subject": "bhai mera account hack ho gaya hai jaldi dekho",
            "body": "Kisi ne unknown device se login karke 2FA band kar diya, turant lock karo!",
        },
    )
    assert high_resp.status_code == 201
    high_ticket = high_resp.json()
    assert high_ticket["detected_language"] == "hinglish"
    assert high_ticket["category"] == "security_incident"
    assert high_ticket["urgency"] == "critical"
    assert high_ticket["confidence_score"] >= 0.75
    assert high_ticket["queue_name"] == "Security"
    assert high_ticket["sla_due_at"] is not None

    # Low-confidence ambiguous ticket -> Triage queue regardless of rules
    low_resp = client.post(
        "/api/tickets",
        json={
            "customer_name": "Test User",
            "customer_email": "user@example.com",
            "subject": "help",
            "body": "check this",
        },
    )
    assert low_resp.status_code == 201
    low_ticket = low_resp.json()
    assert low_ticket["confidence_score"] < 0.75
    assert low_ticket["queue_name"] == "Triage"


def test_agent_correction_tracking_and_audit_message(test_env):
    client, SessionLocal = test_env
    agent_token = _login(client, "agent@cehpoint.co.in", "Agent@123")
    headers = {"Authorization": f"Bearer {agent_token}"}

    # Submit a billing ticket (auto-routed to Billing)
    created = client.post(
        "/api/tickets",
        json={
            "customer_name": "Ankita Das",
            "customer_email": "ankita@example.in",
            "subject": "amar payment katche kintu subscription active hoyni",
            "body": "UPI diye INR 1499 pay korechi kintu plan activate hoyni.",
        },
    ).json()
    assert created["queue_name"] == "Billing"

    queues = {q["name"]: q for q in client.get("/api/queues", headers=headers).json()}
    tech_queue_id = queues["Technical"]["id"]

    # Override category, urgency, and queue
    patch_resp = client.patch(
        f"/api/tickets/{created['ticket_number']}/classify-route",
        headers=headers,
        json={
            "category": "technical",
            "urgency": "critical",
            "queue_id": tech_queue_id,
        },
    )
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["category"] == "technical"
    assert updated["urgency"] == "critical"
    assert updated["queue_name"] == "Technical"
    assert len(updated["corrections"]) == 3

    audit_bodies = [m["body"] for m in updated["messages"] if m["sender_type"] == "system"]
    assert any("changed queue from Billing to Technical" in b for b in audit_bodies)
    assert any("changed category from billing to technical" in b for b in audit_bodies)

    with SessionLocal() as db:
        rows = db.scalars(select(Correction).where(Correction.ticket_id == created["id"])).all()
        assert {r.field_changed for r in rows} == {"category", "urgency", "queue"}


def test_admin_routing_rules_crud_reorder_and_threshold(test_env):
    client, _SessionLocal = test_env
    agent_token = _login(client, "agent@cehpoint.co.in", "Agent@123")
    admin_token = _login(client, "admin@cehpoint.co.in", "Admin@123")

    # Non-admin agent blocked from /api/admin/*
    assert (
        client.get(
            "/api/admin/rules", headers={"Authorization": f"Bearer {agent_token}"}
        ).status_code
        == 403
    )

    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    rules = client.get("/api/admin/rules", headers=admin_headers).json()
    assert len(rules) >= 5

    queues = {q["name"]: q for q in client.get("/api/queues", headers=admin_headers).json()}

    # Create high-priority language-specific rule: banglish + billing -> Security (priority 5)
    create_resp = client.post(
        "/api/admin/rules",
        headers=admin_headers,
        json={
            "priority_order": 5,
            "condition_category": "billing",
            "condition_urgency": "any",
            "condition_language": "banglish",
            "target_queue_id": queues["Account"]["id"],
            "is_active": True,
        },
    )
    assert create_resp.status_code == 201
    new_rule = create_resp.json()
    assert new_rule["condition_language"] == "banglish"

    # Verify intake now uses the priority-5 rule for Banglish billing
    routed = client.post(
        "/api/tickets/import",
        headers=admin_headers,
        json={
            "from_name": "Sayan",
            "from_email": "sayan@example.in",
            "subject": "amar payment katche kintu subscription active hoyni",
            "body": "UPI diye INR 2499 pay korechi kintu subscription activate hoyni.",
        },
    ).json()
    assert routed["queue_name"] == "Account"

    # Toggle inactive -> routing falls back to Billing
    client.patch(
        f"/api/admin/rules/{new_rule['id']}",
        headers=admin_headers,
        json={"is_active": False},
    )
    routed_after = client.post(
        "/api/tickets/import",
        headers=admin_headers,
        json={
            "from_name": "Sayan",
            "from_email": "sayan@example.in",
            "subject": "amar payment katche kintu subscription active hoyni",
            "body": "UPI diye INR 2499 pay korechi kintu subscription activate hoyni.",
        },
    ).json()
    assert routed_after["queue_name"] == "Billing"

    # Update confidence threshold to 0.99 -> high-confidence ticket now goes to Triage
    thresh_resp = client.patch(
        "/api/admin/settings",
        headers=admin_headers,
        json={"confidence_threshold": 0.99},
    )
    assert thresh_resp.status_code == 200
    assert thresh_resp.json()["confidence_threshold"] == 0.99

    triage_ticket = client.post(
        "/api/tickets",
        json={
            "customer_name": "Test",
            "customer_email": "t@example.com",
            "subject": "Refund needed for duplicate charge",
            "body": "Charged twice via UPI, please refund.",
        },
    ).json()
    assert triage_ticket["queue_name"] == "Triage"

    # Delete test rule
    del_resp = client.delete(f"/api/admin/rules/{new_rule['id']}", headers=admin_headers)
    assert del_resp.status_code == 204


def test_trained_ml_model_loaded_and_predicts():
    from app.services.ml_model import get_trained_ml_model

    model = get_trained_ml_model()
    assert model is not None, "Expected /data/ml_model.json to be trained"
    pred = model.predict(
        "amar payment katche kintu subscription active hoyni",
        "UPI diye INR 2499 pay korechi kintu plan activate hoyni.",
    )
    assert pred.detected_language == "banglish"
    assert pred.category == "billing"
    assert pred.overall_confidence >= 0.75


def test_gemini_ai_plus_ml_classification_with_fallback(monkeypatch):
    import httpx
    from app.services import classifier as clf_mod

    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    get_settings.cache_clear()

    class _FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "steps": [
                    {
                        "type": "model_output",
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(
                                    {
                                        "detected_language": "hinglish",
                                        "detected_script": "latin",
                                        "category": "billing",
                                        "urgency": "high",
                                        "confidence_score": 0.93,
                                    }
                                ),
                            }
                        ],
                    }
                ]
            }

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return _FakeResponse()

    monkeypatch.setattr(httpx, "Client", _FakeClient)
    res = clf_mod.classify_ticket(
        "Payment ho gaya par plan chalu nahi hua",
        "UPI se 2499 kat gaya hai.",
        allow_llm=True,
    )
    assert res.provider == "gemini_ai+ml"
    assert res.detected_language == "hinglish"
    assert res.category == "billing"
    assert res.confidence_score >= 0.90

    # Verify automatic fallback to trained ML model when Gemini errors
    class _FailingClient(_FakeClient):
        def post(self, *args, **kwargs):
            raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "Client", _FailingClient)
    fallback_res = clf_mod.classify_ticket(
        "Payment ho gaya par plan chalu nahi hua",
        "UPI se 2499 kat gaya hai.",
        allow_llm=True,
    )
    assert fallback_res.provider == "ml_model"
    assert fallback_res.category == "billing"
    get_settings.cache_clear()
