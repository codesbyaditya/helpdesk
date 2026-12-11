"""Seed default queues, Cehpoint staff accounts, routing rules, and optional synthetic tickets.

Usage:
    python -m scripts.seed_db
    python -m scripts.seed_db --seed-tickets 25
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal, init_db
from app.models import Queue
from app.services.auth_service import ensure_default_users
from app.services.router import ensure_default_routing_rules
from app.services.ticket_service import (
    _create_ticket_record,
    ensure_default_queues,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = REPO_ROOT / "data" / "synthetic_tickets.json"

CATEGORY_TO_QUEUE = {
    "billing": "Billing",
    "technical": "Technical",
    "security_incident": "Security",
    "account": "Account",
    "other": "General",
}

DATASET_LANG_TO_CODE = {
    "english": "en",
    "hindi": "hi",
    "bangla": "bn",
    "hinglish": "hinglish",
    "banglish": "banglish",
}


def seed_synthetic_tickets(db: Session, count: int) -> int:
    if count <= 0:
        return 0
    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Synthetic dataset not found at {DATASET_PATH}. Run scripts.generate_dataset first."
        )

    with DATASET_PATH.open("r", encoding="utf-8") as fh:
        records = json.load(fh)

    queues = {q.name: q for q in db.scalars(select(Queue)).all()}
    inserted = 0
    for rec in records[:count]:
        queue_name = CATEGORY_TO_QUEUE.get(rec["category"], "Triage")
        _create_ticket_record(
            db,
            customer_name=rec["customer_name"],
            customer_email=rec["customer_email"],
            subject=rec["subject"],
            body=rec["body"],
            created_at=datetime.fromisoformat(rec["created_at"]),
            queue_id=queues[queue_name].id,
            detected_language=DATASET_LANG_TO_CODE.get(rec["language"], rec["language"]),
            detected_script=rec["script"],
            category=rec["category"],
            urgency=rec["urgency"],
            confidence_score=0.95,
            status="open",
        )
        inserted += 1
    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Cehpoint helpdesk database.")
    parser.add_argument(
        "--seed-tickets",
        type=int,
        default=0,
        help="Optional number of synthetic tickets to load into the database (default: 0).",
    )
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        queues = ensure_default_queues(db)
        ensure_default_users(db)
        ensure_default_routing_rules(db)
        inserted = seed_synthetic_tickets(db, args.seed_tickets)
        print(f"Seeded {len(queues)} queues: {[q.name for q in queues]}")
        print("Ensured default Cehpoint staff users and routing rules.")
        if inserted:
            print(f"Inserted {inserted} synthetic tickets.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
