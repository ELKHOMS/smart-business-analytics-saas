"""Settings from environment variables (see .env.example)."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _secret() -> str:
    value = os.environ.get("SECRET_KEY")
    if value:
        return value
    # Development fallback: a random key per process. Tokens stop working after a restart,
    # which is the safe failure. Set SECRET_KEY in production.
    return secrets.token_urlsafe(48)


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=lambda: os.environ.get("DATABASE_URL") or f"sqlite:///{BACKEND_DIR / 'saas.db'}")
    secret_key: str = field(default_factory=_secret)
    token_minutes: int = field(default_factory=lambda: int(os.environ.get("ACCESS_TOKEN_MINUTES", "240")))
    cors_origins: tuple[str, ...] = field(default_factory=lambda: tuple(
        o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()))
    seed_demo: bool = field(default_factory=lambda: os.environ.get("SEED_DEMO", "1") == "1")
    demo_password: str = field(default_factory=lambda: os.environ.get("DEMO_PASSWORD", "demo-only-password"))
    max_upload_mb: int = 20


settings = Settings()
