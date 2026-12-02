"""
Operation: Save New York — FastAPI Application Entrypoint.
Mounts modular API routers (/api/*), CORS middleware, lifespan DB seeding,
SSE event loop binding, OpenAPI/Swagger (/docs), and the frontend/ SPA.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from backend.core.config import APP_TITLE, APP_VERSION, CORS_ORIGINS, FRONTEND_DIR, UPLOAD_DIR
from backend.core.events import BROADCASTER
from backend.database import Base, SessionLocal, engine, ensure_schema_migrations, is_sqlite
from backend.routers import analytics, auth, events, incidents, personnel, public
from backend.services import seed_database


@asynccontextmanager
async def lifespan(_: FastAPI):
    BROADCASTER.set_loop(asyncio.get_running_loop())
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield
    if is_sqlite:
        with engine.begin() as conn:
            conn.execute(text("PRAGMA wal_checkpoint(TRUNCATE);"))


def create_app() -> FastAPI:
    application = FastAPI(
        title=APP_TITLE,
        version=APP_VERSION,
        description="Centralized NYC emergency intake, AI-assisted triage, atomic dispatch, and live response tracking.",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(public.router)
    application.include_router(auth.router)
    application.include_router(incidents.router)
    application.include_router(personnel.router)
    application.include_router(analytics.router)
    application.include_router(events.router)

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    application.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

    if FRONTEND_DIR.is_dir():
        application.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

    return application


app = create_app()
