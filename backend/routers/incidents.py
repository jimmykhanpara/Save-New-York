"""Incident CRUD, SQL filtering, triage, dispatch, field status transitions, and duplicate merge."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import secrets

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from backend.core.config import UPLOAD_DIR
from backend.core.events import BROADCASTER
from backend.core.security import get_optional_user, require_coordinator, require_roles, require_staff
from backend.database import get_db
from backend.models import Incident, IncidentLog, Personnel, User
from backend.schemas import (
    AssignUnitRequest,
    IncidentCreateRequest,
    IncidentUpdateRequest,
    MergeRequest,
    NoteCreateRequest,
    StatusUpdateRequest,
    TriageRequest,
)
from backend.services import (
    BOROUGH_COORDS,
    DEPARTMENT_CONTACTS,
    find_potential_duplicates,
    generate_complaint_id,
    serialize_incident,
    utc_now_iso,
)

router = APIRouter(prefix="/api/incidents", tags=["Incidents"])


@router.get("")
def list_incidents(
    q: str = Query(default=""),
    type: str = Query(default=""),
    severity: str = Query(default=""),
    status: str = Query(default=""),
    department: str = Query(default=""),
    borough: str = Query(default=""),
    timeframe: str = Query(default=""),
    sort: str = Query(default="priority"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(require_staff),
):
    query = db.query(Incident).filter(Incident.merged_into_id.is_(None))

    if severity:
        query = query.filter(Incident.severity == severity)
    if borough:
        query = query.filter(Incident.borough == borough)
    if type:
        query = query.filter(Incident.incident_type == type)
    if department:
        if department == "Unassigned":
            query = query.filter(Incident.assigned_department.is_(None))
        else:
            query = query.filter(Incident.assigned_department == department)
    if status:
        if status == "Dispatched":
            query = query.filter(Incident.status.in_(["Dispatched", "Assigned", "Accepted", "En Route"]))
        elif status == "In Progress":
            query = query.filter(Incident.status.in_(["In Progress", "On Scene", "Rescue in Progress"]))
        else:
            query = query.filter(Incident.status == status)
    if timeframe in ("1h", "24h", "7d"):
        hours = {"1h": 1, "24h": 24, "7d": 168}[timeframe]
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        query = query.filter(Incident.reported_at >= cutoff)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Incident.title.ilike(like),
                Incident.complaint_id.ilike(like),
                Incident.location_text.ilike(like),
                Incident.borough.ilike(like),
            )
        )

    rows = query.all()
    units = {p.id: p for p in db.query(Personnel).all()}
    serialized = [serialize_incident(inc, units.get(inc.assigned_personnel_id), include_sensitive=True, include_logs=False) for inc in rows]

    if sort == "waiting":
        serialized.sort(key=lambda x: (x["status"] == "Resolved", -x["waiting_minutes"]))
    elif sort == "newest":
        serialized.sort(key=lambda x: x["reported_at"], reverse=True)
    else:
        serialized.sort(key=lambda x: (-x["priority_score"], x["reported_at"]))

    total = len(serialized)
    return {"incidents": serialized[offset : offset + limit], "total": total, "limit": limit, "offset": offset}


@router.post("", status_code=201)
def create_incident(payload: IncidentCreateRequest, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    now_iso = utc_now_iso()
    default_lat, default_lng = BOROUGH_COORDS.get(payload.borough, (40.7580, -73.9855))
    is_staff_reporter = user is not None and user.role in ("coordinator", "reporter")

    complaint_id = generate_complaint_id(db)
    resolved_severity = "High" if (payload.structural_danger and payload.severity == "Medium") else payload.severity

    inc = Incident(
        complaint_id=complaint_id,
        title=payload.title.strip(),
        incident_type=payload.incident_type,
        severity=resolved_severity,
        verified=is_staff_reporter,
        borough=payload.borough,
        location_text=payload.location_text.strip(),
        lat=payload.lat if payload.lat is not None else default_lat,
        lng=payload.lng if payload.lng is not None else default_lng,
        description=payload.description.strip(),
        people_affected=payload.people_affected,
        potential_injuries=payload.potential_injuries,
        structural_danger=payload.structural_danger,
        status="Reported",
        source_type="Situation Reporter" if (user and user.role == "reporter") else ("Coordinator" if (user and user.role == "coordinator") else "Citizen"),
        reporter_name=(payload.reporter_name.strip() if payload.reporter_name and payload.reporter_name.strip() else (user.full_name if user else "Citizen Report")),
        verifying_authority=f"{user.full_name} ({user.role.title()})" if is_staff_reporter else None,
        reported_at=now_iso,
        verified_at=now_iso if is_staff_reporter else None,
        media_url=payload.media_url.strip() if payload.media_url and payload.media_url.strip() else None,
    )
    db.add(inc)
    db.flush()
    db.add(
        IncidentLog(
            incident_id=inc.id,
            actor_name=inc.reporter_name,
            action="Submitted",
            details=f"Complaint {complaint_id} logged ({inc.incident_type}, {inc.borough}).",
            created_at=now_iso,
        )
    )
    db.commit()
    db.refresh(inc)

    dups = find_potential_duplicates(db, inc)
    staff_data = serialize_incident(inc, None, include_sensitive=True)
    public_data = serialize_incident(inc, None, include_sensitive=False)
    event_name = "critical_alert" if inc.severity == "Critical" else "incident_update"
    BROADCASTER.publish(
        event_name,
        {"type": event_name, "incident": staff_data},
        {"type": event_name, "incident": public_data},
    )
    return {"incident": staff_data if is_staff_reporter else public_data, "potential_duplicates": dups}


ALLOWED_MEDIA_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".webm", ".mov"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


@router.post("/upload")
async def upload_incident_media(file: UploadFile = File(...)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_MEDIA_EXTS:
        raise HTTPException(status_code=400, detail="Unsupported file type. Upload JPG, PNG, WEBP, GIF, MP4, WEBM, or MOV.")
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 10 MB limit.")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = f"{secrets.token_hex(12)}{ext}"
    (UPLOAD_DIR / safe_name).write_bytes(content)
    return {"media_url": f"/uploads/{safe_name}", "filename": file.filename}


@router.get("/{inc_id}")
def get_incident(inc_id: int, db: Session = Depends(get_db), _user: User = Depends(require_staff)):
    inc = (
        db.query(Incident)
        .options(selectinload(Incident.logs))
        .filter(Incident.id == inc_id, Incident.merged_into_id.is_(None))
        .first()
    )
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    unit = db.query(Personnel).filter(Personnel.id == inc.assigned_personnel_id).first() if inc.assigned_personnel_id else None
    data = serialize_incident(inc, unit, include_sensitive=True)
    data["potential_duplicates"] = find_potential_duplicates(db, inc)
    return {"incident": data}


@router.patch("/{inc_id}")
def update_incident_details(
    inc_id: int,
    payload: IncidentUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("coordinator", "reporter")),
):
    inc = db.query(Incident).filter(Incident.id == inc_id, Incident.merged_into_id.is_(None)).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")

    changes: list[str] = []
    if payload.title is not None:
        inc.title = payload.title.strip()
        changes.append("title")
    if payload.borough is not None:
        inc.borough = payload.borough
        changes.append("borough")
    if payload.location_text is not None:
        inc.location_text = payload.location_text.strip()
        changes.append("location")
    if payload.description is not None:
        inc.description = payload.description.strip()
        changes.append("description")
    if payload.people_affected is not None:
        inc.people_affected = payload.people_affected
        changes.append(f"affected={payload.people_affected}")
    if payload.potential_injuries is not None:
        inc.potential_injuries = payload.potential_injuries
        changes.append(f"injuries={payload.potential_injuries}")
    if payload.structural_danger is not None:
        inc.structural_danger = payload.structural_danger
        changes.append(f"structural_danger={payload.structural_danger}")

    now_iso = utc_now_iso()
    detail_msg = payload.note.strip() or (f"Updated field report ({', '.join(changes)})." if changes else "Field details reviewed.")
    db.add(
        IncidentLog(
            incident_id=inc.id,
            actor_name=f"{user.full_name} ({user.role.title()})",
            action="Field Update",
            details=detail_msg,
            created_at=now_iso,
        )
    )
    db.commit()
    db.refresh(inc)

    unit = db.query(Personnel).filter(Personnel.id == inc.assigned_personnel_id).first() if inc.assigned_personnel_id else None
    data = serialize_incident(inc, unit, include_sensitive=True)
    pub = serialize_incident(inc, unit, include_sensitive=False)
    BROADCASTER.publish("incident_update", {"type": "incident_update", "incident": data}, {"type": "incident_update", "incident": pub})
    return {"incident": data}


@router.post("/{inc_id}/notes")
def add_incident_note(
    inc_id: int,
    payload: NoteCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    inc = db.query(Incident).filter(Incident.id == inc_id, Incident.merged_into_id.is_(None)).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    now_iso = utc_now_iso()
    db.add(
        IncidentLog(
            incident_id=inc.id,
            actor_name=f"{user.full_name} ({user.role.title()})",
            action="Ops Note",
            details=payload.note.strip(),
            created_at=now_iso,
        )
    )
    db.commit()
    db.refresh(inc)
    unit = db.query(Personnel).filter(Personnel.id == inc.assigned_personnel_id).first() if inc.assigned_personnel_id else None
    data = serialize_incident(inc, unit, include_sensitive=True)
    BROADCASTER.publish("incident_update", {"type": "incident_update", "incident": data})
    return {"incident": data}


@router.patch("/{inc_id}/triage")
def triage_incident(
    inc_id: int,
    payload: TriageRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_coordinator),
):
    inc = db.query(Incident).filter(Incident.id == inc_id, Incident.merged_into_id.is_(None)).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    now_iso = utc_now_iso()
    inc.severity = payload.severity
    inc.people_affected = payload.people_affected
    inc.verified = payload.verified
    inc.verifying_authority = f"{user.full_name} (Coordinator)"
    inc.verified_at = inc.verified_at or now_iso
    if inc.status == "Reported":
        inc.status = "Under Review"
    db.add(
        IncidentLog(
            incident_id=inc.id,
            actor_name=inc.verifying_authority,
            action="Verified & Triaged",
            details=f"Approved {payload.severity}; {payload.people_affected} affected.",
            created_at=now_iso,
        )
    )
    db.commit()
    db.refresh(inc)
    unit = db.query(Personnel).filter(Personnel.id == inc.assigned_personnel_id).first() if inc.assigned_personnel_id else None
    data = serialize_incident(inc, unit, include_sensitive=True)
    pub = serialize_incident(inc, unit, include_sensitive=False)
    BROADCASTER.publish("incident_update", {"type": "incident_update", "incident": data}, {"type": "incident_update", "incident": pub})
    return {"incident": data}


@router.post("/{inc_id}/assign")
def assign_unit(
    inc_id: int,
    payload: AssignUnitRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_coordinator),
):
    inc = db.query(Incident).filter(Incident.id == inc_id, Incident.merged_into_id.is_(None)).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    if inc.status == "Resolved":
        raise HTTPException(status_code=400, detail="Cannot assign a unit to a resolved incident.")

    unit = db.query(Personnel).filter(Personnel.id == payload.personnel_id).first()
    if not unit:
        raise HTTPException(status_code=404, detail="Personnel unit not found.")
    if unit.status != "Available" and unit.active_incident_id != inc.id:
        raise HTTPException(status_code=409, detail=f"{unit.name} is currently {unit.status} and cannot be double-booked.")

    if inc.assigned_personnel_id and inc.assigned_personnel_id != unit.id:
        prev = db.query(Personnel).filter(Personnel.id == inc.assigned_personnel_id).first()
        if prev:
            prev.status = "Available"
            prev.active_incident_id = None

    now_iso = utc_now_iso()
    dept = payload.department or unit.department
    inc.assigned_personnel_id = unit.id
    inc.assigned_department = dept
    inc.official_contact = DEPARTMENT_CONTACTS.get(dept, DEPARTMENT_CONTACTS["Disaster Response"])
    inc.verified = True
    inc.verifying_authority = inc.verifying_authority or f"{user.full_name} (Coordinator)"
    inc.verified_at = inc.verified_at or now_iso
    inc.status = "Dispatched"
    inc.dispatched_at = inc.dispatched_at or now_iso
    unit.status = "Assigned"
    unit.active_incident_id = inc.id

    db.add(
        IncidentLog(
            incident_id=inc.id,
            actor_name=f"{user.full_name} (Coordinator)",
            action="Dispatched",
            details=f"Dispatched {unit.name} ({dept} · {unit.vehicle}).",
            created_at=now_iso,
        )
    )
    db.commit()
    db.refresh(inc)
    data = serialize_incident(inc, unit, include_sensitive=True)
    pub = serialize_incident(inc, unit, include_sensitive=False)
    BROADCASTER.publish("incident_update", {"type": "incident_update", "incident": data}, {"type": "incident_update", "incident": pub})
    return {"incident": data}


@router.patch("/{inc_id}/status")
def update_status(
    inc_id: int,
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("coordinator", "responder")),
):
    inc = db.query(Incident).filter(Incident.id == inc_id, Incident.merged_into_id.is_(None)).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    if not inc.assigned_personnel_id and payload.status != "Resolved":
        raise HTTPException(status_code=400, detail="Assign a rescue unit before updating field dispatch status.")

    now_iso = utc_now_iso()
    inc.status = payload.status
    if payload.status == "Dispatched" and not inc.dispatched_at:
        inc.dispatched_at = now_iso
    if payload.status == "Accepted" and not inc.accepted_at:
        inc.accepted_at = now_iso
    if payload.status in ("En Route", "On Scene", "In Progress"):
        inc.accepted_at = inc.accepted_at or now_iso
    if payload.status in ("On Scene", "In Progress") and not inc.on_scene_at:
        inc.on_scene_at = now_iso

    unit = db.query(Personnel).filter(Personnel.id == inc.assigned_personnel_id).first() if inc.assigned_personnel_id else None
    if unit:
        if payload.status in ("Dispatched", "Accepted"):
            unit.status = "Assigned"
        elif payload.status == "En Route":
            unit.status = "En Route"
        elif payload.status == "On Scene":
            unit.status = "On Scene"
        elif payload.status == "In Progress":
            unit.status = "On Operation"
        elif payload.status == "Resolved":
            unit.status = "Available"
            unit.active_incident_id = None

    if payload.status == "Resolved":
        inc.accepted_at = inc.accepted_at or now_iso
        inc.on_scene_at = inc.on_scene_at or now_iso
        inc.resolved_at = now_iso
        inc.resolution_notes = payload.note.strip() or "Emergency resolved and area secured."

    db.add(
        IncidentLog(
            incident_id=inc.id,
            actor_name=user.full_name,
            action=payload.status,
            details=payload.note.strip() or f"Field status updated to {payload.status}.",
            created_at=now_iso,
        )
    )
    db.commit()
    db.refresh(inc)
    data = serialize_incident(inc, unit, include_sensitive=True)
    pub = serialize_incident(inc, unit, include_sensitive=False)
    BROADCASTER.publish("incident_update", {"type": "incident_update", "incident": data}, {"type": "incident_update", "incident": pub})
    return {"incident": data}


@router.post("/{inc_id}/merge")
def merge_incidents(
    inc_id: int,
    payload: MergeRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_coordinator),
):
    if payload.source_incident_id == inc_id:
        raise HTTPException(status_code=400, detail="Cannot merge an incident into itself.")
    target = db.query(Incident).filter(Incident.id == inc_id, Incident.merged_into_id.is_(None)).first()
    source = db.query(Incident).filter(Incident.id == payload.source_incident_id, Incident.merged_into_id.is_(None)).first()
    if not target or not source:
        raise HTTPException(status_code=404, detail="Target or source incident not found.")

    target.duplicate_count += source.duplicate_count
    target.people_affected = max(target.people_affected, source.people_affected)
    target.potential_injuries = max(target.potential_injuries, source.potential_injuries)
    target.description = f"{target.description}\n[Merged {source.complaint_id}]: {source.description}"
    source.merged_into_id = target.id
    if source.assigned_personnel_id:
        prev = db.query(Personnel).filter(Personnel.id == source.assigned_personnel_id).first()
        if prev:
            prev.status = "Available"
            prev.active_incident_id = None

    db.add(
        IncidentLog(
            incident_id=target.id,
            actor_name=f"{user.full_name} (Coordinator)",
            action="Merged Duplicate",
            details=f"Merged {source.complaint_id} into {target.complaint_id}.",
            created_at=utc_now_iso(),
        )
    )
    db.commit()
    db.refresh(target)
    unit = db.query(Personnel).filter(Personnel.id == target.assigned_personnel_id).first() if target.assigned_personnel_id else None
    data = serialize_incident(target, unit, include_sensitive=True)
    pub = serialize_incident(target, unit, include_sensitive=False)
    BROADCASTER.publish("incident_update", {"type": "incident_update", "incident": data}, {"type": "incident_update", "incident": pub})
    return {"incident": data}
