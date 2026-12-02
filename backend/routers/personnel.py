"""Personnel monitoring, unit onboarding, and availability management routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.core.events import BROADCASTER
from backend.core.security import require_coordinator, require_roles, require_staff
from backend.database import get_db
from backend.models import Incident, IncidentLog, Personnel, User
from backend.schemas import PersonnelCreateRequest, PersonnelStatusRequest
from backend.services import BOROUGH_COORDS, serialize_personnel, utc_now_iso

router = APIRouter(prefix="/api/personnel", tags=["Personnel"])


@router.get("")
def list_personnel(
    department: str = Query(default=""),
    status: str = Query(default=""),
    borough: str = Query(default=""),
    db: Session = Depends(get_db),
    _user: User = Depends(require_staff),
):
    query = db.query(Personnel)
    if department:
        query = query.filter(Personnel.department == department)
    if status:
        query = query.filter(Personnel.status == status)
    if borough:
        query = query.filter(Personnel.borough == borough)
    rows = query.order_by(Personnel.id.asc()).all()
    return {"personnel": [serialize_personnel(p) for p in rows]}


@router.post("", status_code=201)
def create_personnel(
    payload: PersonnelCreateRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_coordinator),
):
    if db.query(Personnel.id).filter(Personnel.name == payload.name.strip()).first():
        raise HTTPException(status_code=409, detail="A rescue unit with that name already exists.")
    lat, lng = BOROUGH_COORDS.get(payload.borough, (40.7580, -73.9855))
    unit = Personnel(
        name=payload.name.strip(),
        department=payload.department,
        role_type=payload.role_type,
        team_size=payload.team_size,
        vehicle=payload.vehicle.strip(),
        radio_channel=payload.radio_channel.strip().upper(),
        status="Available",
        active_incident_id=None,
        borough=payload.borough,
        lat=lat,
        lng=lng,
    )
    db.add(unit)
    db.commit()
    db.refresh(unit)
    data = serialize_personnel(unit)
    BROADCASTER.publish("incident_update", {"type": "personnel_update", "personnel": data})
    return {"personnel": data}


@router.patch("/{person_id}/status")
def update_personnel_status(
    person_id: int,
    payload: PersonnelStatusRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("coordinator", "responder")),
):
    p = db.query(Personnel).filter(Personnel.id == person_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Personnel unit not found.")
    if payload.status == "On Leave" and p.active_incident_id is not None:
        raise HTTPException(status_code=409, detail="Cannot mark unit On Leave while assigned to an active incident.")

    prev_inc_id = p.active_incident_id
    p.status = payload.status
    if payload.status in ("Available", "On Leave"):
        p.active_incident_id = None
        if prev_inc_id:
            prev_inc = db.query(Incident).filter(Incident.id == prev_inc_id).first()
            if prev_inc and prev_inc.assigned_personnel_id == p.id and prev_inc.status != "Resolved":
                prev_inc.assigned_personnel_id = None
                prev_inc.assigned_department = None
                prev_inc.status = "Under Review"

    if prev_inc_id:
        db.add(
            IncidentLog(
                incident_id=prev_inc_id,
                actor_name=user.full_name,
                action="Unit Status",
                details=f"{p.name} status updated to {payload.status}.",
                created_at=utc_now_iso(),
            )
        )

    db.commit()
    db.refresh(p)
    data = serialize_personnel(p)
    BROADCASTER.publish("incident_update", {"type": "personnel_update", "personnel": data})
    return {"personnel": data, "status": p.status}
