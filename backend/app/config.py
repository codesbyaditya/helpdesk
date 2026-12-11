from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Dict, List

from dotenv import load_dotenv
from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SETTINGS_PATH = REPO_ROOT / "settings.json"
ENV_PATH = REPO_ROOT / ".env"

if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH, override=False)


class AppSettings(BaseModel):
    app_name: str = "Cehpoint Support Desk"
    database_url: str = "sqlite:///./data/cehpoint_helpdesk.db"
    ml_model_path: str = "./data/ml_model.json"
    default_queue: str = "Triage"
    ticket_prefix: str = "CEH"
    ticket_start_number: int = 1001
    allowed_staff_domain: str = "cehpoint.co.in"
    auth_token_expire_minutes: int = Field(default=480, ge=5)
    llm_provider: str = "gemini"
    llm_endpoint: str = "https://generativelanguage.googleapis.com/v1beta/interactions"
    llm_model: str = "gemini-3.5-flash-lite"
    api_key_env: str = "GEMINI_API_KEY"
    gemini_api_key: str = ""
    confidence_threshold: float = Field(default=0.75, ge=0.0, le=1.0)
    sla_minutes: Dict[str, int] = Field(
        default_factory=lambda: {
            "critical": 30,
            "high": 120,
            "medium": 480,
            "low": 1440,
        }
    )
    supported_languages: List[str] = Field(
        default_factory=lambda: [
            "english",
            "hindi",
            "bangla",
            "hinglish",
            "banglish",
        ]
    )

    @property
    def resolved_database_url(self) -> str:
        """Resolve relative SQLite URLs against the repository root."""
        override = os.getenv("CEHPOINT_DATABASE_URL")
        url = override or self.database_url
        if url.startswith("sqlite:///./"):
            rel_path = url.removeprefix("sqlite:///./")
            abs_path = (REPO_ROOT / rel_path).resolve()
            abs_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{abs_path.as_posix()}"
        return url

    @property
    def resolved_ml_model_path(self) -> Path:
        """Resolve relative ML model artifact path against repository root."""
        override = os.getenv("CEHPOINT_ML_MODEL_PATH")
        raw_path = override or self.ml_model_path
        path = Path(raw_path)
        if not path.is_absolute():
            path = (REPO_ROOT / raw_path).resolve()
        return path

    @property
    def resolved_llm_api_key(self) -> str:
        """Return Gemini API key from environment/.env or settings.json."""
        env_key = os.getenv(self.api_key_env, "").strip()
        if env_key:
            return env_key
        return self.gemini_api_key.strip()

    @property
    def auth_secret_key(self) -> str:
        """Return HMAC signing secret for JWT tokens."""
        return os.getenv(
            "CEHPOINT_AUTH_SECRET",
            "cehpoint-local-dev-signing-secret-change-in-production",
        )


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Load application configuration from settings.json."""
    settings_path = Path(os.getenv("CEHPOINT_SETTINGS_PATH", str(DEFAULT_SETTINGS_PATH)))
    if not settings_path.exists():
        return AppSettings()

    with settings_path.open("r", encoding="utf-8") as fh:
        raw = json.load(fh)
    return AppSettings(**raw)


def update_confidence_threshold(new_threshold: float) -> AppSettings:
    """Persist updated confidence_threshold into settings.json and refresh cache."""
    settings_path = Path(os.getenv("CEHPOINT_SETTINGS_PATH", str(DEFAULT_SETTINGS_PATH)))
    if settings_path.exists():
        with settings_path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)
    else:
        raw = AppSettings().model_dump()

    raw["confidence_threshold"] = round(float(new_threshold), 4)
    settings_path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
    get_settings.cache_clear()
    return get_settings()
