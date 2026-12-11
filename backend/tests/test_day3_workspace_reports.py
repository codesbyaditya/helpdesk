from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import create_app
from app.services.auth_service import ensure_default_users
from app.services.router import ensure_default_routing_rules
from app.services.ticket_service import ensure_default_queues


@pytest.fixture()
def test_env(tmp_path: Path, monkeypatch):
    repo_settings = Path(__file__).resolve().parents[2] / "settings.json"
    temp_settings = tmp_path / "settings.json"
    shutil.copyfile(repo_settings, temp_settings)
    monkeypatch.setenv("CEHPOINT_SETTINGS_PATH", str(temp_settings))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    get_settings.cache_clear()

    db_file = tmp_path / "test_day3.db"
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
        yield client

    engine.dispose()
    get_settings.cache_clear()


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_messages_internal_notes_status_and_public_track_isolation(test_env):
    client = test_env
    agent_token = _login(client, "agent@cehpoint.co.in", "Agent@123")
    headers = {"Authorization": f"Bearer {agent_token}"}

    # 1. Customer submits a Hinglish billing ticket
    created = client.post(
        "/api/tickets",
        json={
            "customer_name": "Raghav Verma",
            "customer_email": "raghav@example.in",
            "subject": "UPI se payment kat gaya par plan active nahi hua",
            "body": "Maine 2499 pay kiya par subscription abhi tak active nahi hua.",
        },
    ).json()
    t_num = created["ticket_number"]
    assert created["sla_due_at"] is not None
    assert created["sla_remaining_seconds"] is not None
    assert created["first_responded_at"] is None
    assert created["resolved_at"] is None

    # 2. Agent adds a PRIVATE internal note first (must NOT set first_responded_at)
    note_resp = client.post(
        f"/api/tickets/{t_num}/messages",
        headers=headers,
        json={"body": "INTERNAL: Checking Razorpay webhook log #8812.", "is_internal_note": True},
    )
    assert note_resp.status_code == 201
    after_note = note_resp.json()
    assert after_note["first_responded_at"] is None

    # 3. Agent sends a PUBLIC reply (must set first_responded_at)
    reply_resp = client.post(
        f"/api/tickets/{t_num}/messages",
        headers=headers,
        json={
            "body": "Namaste Raghav, hum aapki UPI payment verify kar rahe hain.",
            "is_internal_note": False,
        },
    )
    assert reply_resp.status_code == 201
    after_reply = reply_resp.json()
    first_resp_ts = after_reply["first_responded_at"]
    assert first_resp_ts is not None

    # 4. Agent updates status to in_progress, then resolved (must set resolved_at & log system msg)
    prog_resp = client.patch(
        f"/api/tickets/{t_num}/status",
        headers=headers,
        json={"status": "in_progress"},
    )
    assert prog_resp.status_code == 200
    assert prog_resp.json()["status"] == "in_progress"
    assert prog_resp.json()["resolved_at"] is None

    res_resp = client.patch(
        f"/api/tickets/{t_num}/status",
        headers=headers,
        json={"status": "resolved"},
    )
    assert res_resp.status_code == 200
    resolved_ticket = res_resp.json()
    assert resolved_ticket["status"] == "resolved"
    assert resolved_ticket["resolved_at"] is not None
    assert any(
        m["sender_type"] == "system" and "changed status from in_progress to resolved" in m["body"]
        for m in resolved_ticket["messages"]
    )

    # 5. Public /track shows customer message + public agent reply ONLY (no private note or system logs)
    tracked = client.get(
        "/api/tickets/track",
        params={"ticket_number": t_num, "email": "raghav@example.in"},
    )
    assert tracked.status_code == 200
    public_msgs = tracked.json()["messages"]
    assert len(public_msgs) == 2
    assert [m["sender_type"] for m in public_msgs] == ["customer", "agent"]
    assert all("INTERNAL:" not in m["body"] for m in public_msgs)
    assert all("changed status" not in m["body"] for m in public_msgs)


def test_multilingual_draft_reply_fallback_and_llm(test_env, monkeypatch):
    client = test_env
    agent_token = _login(client, "agent@cehpoint.co.in", "Agent@123")
    headers = {"Authorization": f"Bearer {agent_token}"}

    # Hindi Devanagari ticket -> fallback draft in Devanagari Hindi
    hi_ticket = client.post(
        "/api/tickets",
        json={
            "customer_name": "अमित कुमार",
            "customer_email": "amit@example.in",
            "subject": "मेरे खाते से दो बार पैसे कट गए हैं",
            "body": "UPI से पेमेंट करते समय INR 999 दो बार कट गए, कृपया रिफंड करें।",
        },
    ).json()
    hi_draft = client.post(
        f"/api/tickets/{hi_ticket['ticket_number']}/draft-reply", headers=headers
    )
    assert hi_draft.status_code == 200
    hi_data = hi_draft.json()
    assert hi_data["language"] == "hi"
    assert hi_data["source"] == "fallback"
    assert any(0x0900 <= ord(ch) <= 0x097F for ch in hi_data["draft"])

    # Banglish ticket -> fallback draft in Latin Banglish
    bn_en_ticket = client.post(
        "/api/tickets",
        json={
            "customer_name": "Sayan Mukherjee",
            "customer_email": "sayan@example.in",
            "subject": "amar payment katche kintu subscription active hoyni",
            "body": "Sokal e UPI diye INR 2499 pay korechi kintu plan active hoyni.",
        },
    ).json()
    bn_en_draft = client.post(
        f"/api/tickets/{bn_en_ticket['ticket_number']}/draft-reply", headers=headers
    )
    assert bn_en_draft.status_code == 200
    bn_en_data = bn_en_draft.json()
    assert bn_en_data["language"] == "banglish"
    assert bn_en_data["source"] == "fallback"
    assert "Nomoshkar" in bn_en_data["draft"]

    # Verify draft-reply did NOT auto-send any message to the ticket
    detail = client.get(f"/api/tickets/{bn_en_ticket['ticket_number']}", headers=headers).json()
    assert not any(m["sender_type"] == "agent" for m in detail["messages"])

    # Mock Gemini Interactions API -> returns source="llm"
    import httpx

    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key")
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
                                        "reply_text": "Nomoshkar Sayan, apnar UPI transaction amra verify korchi."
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
    llm_draft = client.post(
        f"/api/tickets/{bn_en_ticket['ticket_number']}/draft-reply", headers=headers
    )
    assert llm_draft.status_code == 200
    assert llm_draft.json()["source"] == "llm"
    assert "Nomoshkar Sayan" in llm_draft.json()["draft"]
    get_settings.cache_clear()


def test_reports_summary_aggregation_and_accuracy(test_env):
    client = test_env

    # Unauthenticated blocked
    assert client.get("/api/reports/summary").status_code == 401

    token = _login(client, "admin@cehpoint.co.in", "Admin@123")
    headers = {"Authorization": f"Bearer {token}"}

    # Create 2 tickets: 1 English billing (corrected), 1 Bangla security (uncorrected & replied + resolved)
    t1 = client.post(
        "/api/tickets",
        json={
            "customer_name": "Riya Kapoor",
            "customer_email": "riya@example.in",
            "subject": "Double charge on Razorpay invoice",
            "body": "Paid INR 2499 twice via Razorpay, please refund.",
        },
    ).json()

    t2 = client.post(
        "/api/tickets",
        json={
            "customer_name": "সৌমিতা সেন",
            "customer_email": "soumita@example.in",
            "subject": "আমার অ্যাকাউন্ট হ্যাক হয়ে গেছে",
            "body": "অচেনা ডিভাইস থেকে লগইন হয়েছে, এখনই লক করুন!",
        },
    ).json()

    # Correct queue on t1 (Billing -> Technical)
    queues = {q["name"]: q for q in client.get("/api/queues", headers=headers).json()}
    client.patch(
        f"/api/tickets/{t1['ticket_number']}/classify-route",
        headers=headers,
        json={"queue_id": queues["Technical"]["id"]},
    )

    # Reply & resolve t2
    client.post(
        f"/api/tickets/{t2['ticket_number']}/messages",
        headers=headers,
        json={"body": "নমস্কার, আমরা আপনার অ্যাকাউন্ট সুরক্ষিত করেছি।", "is_internal_note": False},
    )
    client.patch(
        f"/api/tickets/{t2['ticket_number']}/status",
        headers=headers,
        json={"status": "resolved"},
    )

    summary_resp = client.get("/api/reports/summary", headers=headers)
    assert summary_resp.status_code == 200
    summary = summary_resp.json()

    assert summary["total_tickets"] == 2
    assert summary["open_count"] == 1
    assert summary["resolved_count"] == 1
    assert summary["classified_tickets_count"] == 2
    assert summary["corrected_routing_count"] == 1
    assert summary["overall_routing_accuracy_pct"] == 50.0
    assert summary["avg_first_response_minutes"] is not None

    acc_by_lang = {item["language"]: item for item in summary["per_language_accuracy"]}
    assert acc_by_lang["en"]["accuracy_pct"] == 0.0
    assert acc_by_lang["bn"]["accuracy_pct"] == 100.0
    assert summary["benchmark_report"] is not None
    assert summary["benchmark_report"]["total_tickets"] == 600
