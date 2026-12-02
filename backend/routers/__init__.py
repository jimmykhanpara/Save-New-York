"""Modular FastAPI APIRouter package."""

from backend.routers import analytics, auth, events, incidents, personnel, public

__all__ = ["analytics", "auth", "events", "incidents", "personnel", "public"]
