"""Analytics, audit history, and demo administration endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.core.config import DEMO_MODE
from backend.core.events import BROADCASTER
from backend.core.security import get_optional_user, require_staff
from backend.database import get_db
from backend.models import Incident, IncidentLog, Personnel, User
from backend.services import parse_iso, reset_demo_database

router = APIRouter(prefix="/api", tags=["Analytics & Audit"])


@router.get("/analytics")
def get_analytics(
    timeframe: str = Query(default="all"),
    db: Session = Depends(get_db),
    _user: User = Depends(require_staff),
):
    query = db.query(Incident).filter(Incident.merged_into_id.is_(None))
    if timeframe in ("1h", "24h", "7d"):
        hours = {"1h": 1, "24h": 24, "7d": 168}[timeframe]
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        query = query.filter(Incident.reported_at >= cutoff)

    rows = query.all()
    people = db.query(Personnel).all()
    by_borough: dict[str, int] = {}
    by_severity = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
    by_type: dict[str, int] = {}
    by_department: dict[str, int] = {}
    disp_mins: list[float] = []
    res_mins: list[float] = []

    for i in rows:
        by_borough[i.borough] = by_borough.get(i.borough, 0) + 1
        by_severity[i.severity] = by_severity.get(i.severity, 0) + 1
        by_type[i.incident_type] = by_type.get(i.incident_type, 0) + 1
        dept = i.assigned_department or "Unassigned"
        by_department[dept] = by_department.get(dept, 0) + 1
        rep_dt = parse_iso(i.reported_at)
        disp_dt = parse_iso(i.dispatched_at)
        res_dt = parse_iso(i.resolved_at)
        if rep_dt and disp_dt:
            disp_mins.append(max(0.0, (disp_dt - rep_dt).total_seconds() / 60.0))
        if rep_dt and res_dt:
            res_mins.append(max(0.0, (res_dt - rep_dt).total_seconds() / 60.0))

    avg = lambda arr: round(sum(arr) / len(arr), 1) if arr else 0.0
    return {
        "timeframe": timeframe,
        "summary": {
            "total_incidents": len(rows),
            "active_incidents": sum(1 for r in rows if r.status != "Resolved"),
            "critical_active": sum(1 for r in rows if r.severity == "Critical" and r.status != "Resolved"),
            "resolved_incidents": sum(1 for r in rows if r.status == "Resolved"),
            "avg_dispatch_mins": avg(disp_mins),
            "avg_resolve_mins": avg(res_mins),
            "personnel": {
                "available": sum(1 for p in people if p.status == "Available"),
                "on_operation": sum(1 for p in people if p.status in ("On Operation", "On Scene")),
                "en_route": sum(1 for p in people if p.status in ("Assigned", "En Route")),
                "on_leave": sum(1 for p in people if p.status == "On Leave"),
            },
        },
        "by_borough": by_borough,
        "by_severity": by_severity,
        "by_type": by_type,
        "by_department": by_department,
    }


@router.get("/audit")
def get_audit_history(
    q: str = Query(default=""),
    action: str = Query(default=""),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(require_staff),
):
    query = db.query(IncidentLog, Incident.complaint_id).join(Incident, IncidentLog.incident_id == Incident.id)
    if action:
        query = query.filter(IncidentLog.action == action)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Incident.complaint_id.ilike(like),
                IncidentLog.actor_name.ilike(like),
                IncidentLog.action.ilike(like),
                IncidentLog.details.ilike(like),
            )
        )
    total = query.count()
    rows = query.order_by(IncidentLog.created_at.desc(), IncidentLog.id.desc()).offset(offset).limit(limit).all()
    return {
        "total": total,
        "logs": [
            {
                "id": log.id,
                "complaint_id": complaint_id,
                "actor_name": log.actor_name,
                "action": log.action,
                "details": log.details,
                "created_at": log.created_at,
            }
            for log, complaint_id in rows
        ],
    }


@router.post("/admin/reset-demo")
def reset_demo(db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    is_coordinator = user is not None and user.role == "coordinator"
    if not DEMO_MODE and not is_coordinator:
        raise HTTPException(status_code=403, detail="Demo reset requires Coordinator permissions or DEMO_MODE enabled.")
    reset_demo_database(db)
    BROADCASTER.publish("incident_update", {"type": "demo_reset"}, {"type": "demo_reset"})
    return {"status": "reset", "message": "Database restored to clean NYC emergency baseline."}
