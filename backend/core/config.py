"""Centralized environment-driven configuration."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
UPLOAD_DIR = BASE_DIR / "uploads"

APP_TITLE = "Save New York — Emergency Response Coordination API"
APP_VERSION = "2.1.0"

DEFAULT_SQLITE_URL = f"sqlite:///{(BASE_DIR / 'save_nyc.db').as_posix()}"
DATABASE_URL = os.environ.get("DATABASE_URL", DEFAULT_SQLITE_URL)

JWT_SECRET = os.environ.get("SAVE_NYC_SECRET", "savenyc-fastapi-jwt-secret-2026-dev")
JWT_EXPIRE_MINUTES = int(os.environ.get("JWT_EXPIRE_MINUTES", "720"))

DEMO_MODE = os.environ.get("DEMO_MODE", "true").lower() in ("1", "true", "yes")
CORS_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CORS_ORIGINS", "*").split(",")
    if origin.strip()
]

OAUTH_PROVIDERS = {
    "google": bool(os.environ.get("GOOGLE_CLIENT_ID") and os.environ.get("GOOGLE_CLIENT_SECRET")),
    "apple": bool(os.environ.get("APPLE_CLIENT_ID") and os.environ.get("APPLE_TEAM_ID")),
}

ROLE_ACCESS_PINS = {
    "coordinator": os.environ.get("COORDINATOR_PIN", "4101"),
    "reporter": os.environ.get("REPORTER_PIN", "4202"),
    "responder": os.environ.get("RESPONDER_PIN", "4303"),
}
