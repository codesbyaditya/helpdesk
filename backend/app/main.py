from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.routers.auth import router as auth_router
from app.routers.queues import router as queues_router
from app.routers.reports import router as reports_router
from app.routers.rules import router as rules_router
from app.routers.tickets import router as tickets_router
from app.services.auth_service import ensure_default_users
from app.services.router import ensure_default_routing_rules
from app.services.ticket_service import ensure_default_queues


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        ensure_default_queues(db)
        ensure_default_users(db)
        ensure_default_routing_rules(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        description="Multilingual customer support helpdesk backend for Cehpoint.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth_router)
    app.include_router(queues_router)
    app.include_router(reports_router)
    app.include_router(tickets_router)
    app.include_router(rules_router)

    @app.get("/api/health", tags=["health"])
    def health_check():
        current = get_settings()
        return {
            "status": "ok",
            "app_name": current.app_name,
            "default_queue": current.default_queue,
            "confidence_threshold": current.confidence_threshold,
        }

    return app


app = create_app()
