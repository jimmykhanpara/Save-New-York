"""Public Citizen Portal, live map API, and health-check endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.config import APP_VERSION
from backend.core.security import get_optional_user
from backend.database import get_db
from backend.models import Incident, Personnel, User
from backend.services import compute_priority_score, compute_waiting_minutes, serialize_incident, utc_now_iso

router = APIRouter(prefix="/api", tags=["Public & Map"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected", "version": APP_VERSION, "timestamp": utc_now_iso()}


@router.get("/incidents/track/{complaint_id}")
def track_complaint(complaint_id: str, db: Session = Depends(get_db)):
    inc = (
        db.query(Incident)
        .filter(Incident.complaint_id == complaint_id.strip().upper(), Incident.merged_into_id.is_(None))
        .first()
    )
    if not inc:
        raise HTTPException(status_code=404, detail="Complaint ID not found.")
    unit = db.query(Personnel).filter(Personnel.id == inc.assigned_personnel_id).first() if inc.assigned_personnel_id else None
    return {"incident": serialize_incident(inc, unit, include_sensitive=False)}


@router.get("/public/overview")
def public_overview(
    borough: str = Query(default=""),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    query = db.query(Incident).filter(Incident.merged_into_id.is_(None))
    if borough:
        query = query.filter(Incident.borough == borough)
    rows = query.order_by(Incident.reported_at.desc()).limit(limit).all()
    units = {p.id: p for p in db.query(Personnel).all()}
    return {
        "incidents": [serialize_incident(r, units.get(r.assigned_personnel_id), include_sensitive=False) for r in rows],
        "summary": {
            "active_incidents": sum(1 for r in rows if r.status != "Resolved"),
            "resolved_incidents": sum(1 for r in rows if r.status == "Resolved"),
        },
    }


@router.get("/map/live")
def live_map_feed(
    include_resolved: bool = Query(default=False),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    """Live map API returning residential/incident coordinates, reporter name, progress stage, and allocated team."""
    is_staff = user is not None and user.role in ("coordinator", "reporter", "responder")
    query = db.query(Incident).filter(Incident.merged_into_id.is_(None))
    if not include_resolved:
        query = query.filter(Incident.status != "Resolved")
    incidents = query.order_by(Incident.reported_at.desc()).all()
    units = {p.id: p for p in db.query(Personnel).all()}

    map_incidents = []
    dispatch_links = []
    for inc in incidents:
        unit = units.get(inc.assigned_personnel_id) if inc.assigned_personnel_id else None
        map_incidents.append(
            {
                "id": inc.id,
                "complaint_id": inc.complaint_id,
                "title": inc.title,
                "incident_type": inc.incident_type,
                "severity": inc.severity,
                "status": inc.status,
                "borough": inc.borough,
                "location_text": inc.location_text,
                "lat": inc.lat,
                "lng": inc.lng,
                "reporter_name": inc.reporter_name,
                "assigned_department": inc.assigned_department,
                "assigned_unit_name": unit.name if unit else None,
                "assigned_unit_status": unit.status if unit else None,
                "assigned_unit_vehicle": unit.vehicle if unit else None,
                "priority_score": compute_priority_score(inc),
                "waiting_minutes": compute_waiting_minutes(inc),
                "reported_at": inc.reported_at,
                "dispatched_at": inc.dispatched_at,
                "accepted_at": inc.accepted_at,
                "on_scene_at": inc.on_scene_at,
                "resolved_at": inc.resolved_at,
                "media_url": inc.media_url,
            }
        )
        if unit and inc.status != "Resolved":
            dispatch_links.append(
                {
                    "incident_id": inc.id,
                    "complaint_id": inc.complaint_id,
                    "unit_name": unit.name,
                    "department": unit.department,
                    "status": inc.status,
                    "from": [unit.lat, unit.lng],
                    "to": [inc.lat, inc.lng],
                }
            )

    map_units = [
        {
            "id": p.id,
            "name": p.name,
            "department": p.department,
            "role_type": p.role_type,
            "status": p.status,
            "borough": p.borough,
            "active_incident_id": p.active_incident_id,
            "lat": p.lat,
            "lng": p.lng,
            **({"radio_channel": p.radio_channel} if is_staff else {}),
        }
        for p in units.values()
    ]

    return {
        "incidents": map_incidents,
        "personnel": map_units,
        "dispatch_links": dispatch_links,
        "updated_at": utc_now_iso(),
    }
