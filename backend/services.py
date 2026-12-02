"""
Business logic & domain services for Operation: Save New York.
Handles AI threat assessment, Smart Priority Score, Haversine duplicate detection,
collision-safe complaint ID generation, serialization, and NYC demo seeding.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.core.security import hash_password
from backend.models import Incident, IncidentLog, Personnel, User

BOROUGH_COORDS = {
    "Manhattan": (40.7580, -73.9855),
    "Brooklyn": (40.6892, -73.9857),
    "Queens": (40.7343, -73.8698),
    "Bronx": (40.8296, -73.9262),
    "Staten Island": (40.6437, -74.0759),
}

DEPARTMENT_CONTACTS = {
    "Fire": "FDNY Command Desk · (212) 555-0140",
    "Medical": "NYC EMS Dispatch · (212) 555-0188",
    "Police": "NYPD ESU Desk · (212) 555-0122",
    "Disaster Response": "Baxter Ops Command · (212) 555-0100",
}

SEVERITY_WEIGHTS = {"Critical": 50, "High": 35, "Medium": 20, "Low": 10}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def compute_waiting_minutes(inc: Incident) -> int:
    rep = parse_iso(inc.reported_at)
    if not rep:
        return 0
    end = parse_iso(inc.resolved_at) or datetime.now(timezone.utc)
    return max(0, int((end - rep).total_seconds() // 60))


def compute_priority_score(inc: Incident) -> int:
    if inc.status == "Resolved":
        return 0
    sev = SEVERITY_WEIGHTS.get(inc.severity, 10)
    people = min(25, round(max(1, inc.people_affected) * 0.5))
    wait = min(25, compute_waiting_minutes(inc) // 5)
    dups = min(10, (max(1, inc.duplicate_count) - 1) * 2)
    return min(100, sev + people + wait + dups)


def generate_ai_assessment(inc: Incident) -> dict[str, Any]:
    type_weights = {
        "Explosion": 28,
        "Structural Collapse": 26,
        "Fire": 24,
        "Medical Emergency": 20,
        "Accident": 18,
        "Natural Disaster": 18,
        "Other Emergencies": 14,
    }
    score = type_weights.get(inc.incident_type, 15)
    score += min(25, round(max(1, inc.people_affected) * 0.6))
    score += min(20, max(0, inc.potential_injuries) * 2)
    if inc.structural_danger:
        score += 15
    score += min(12, compute_waiting_minutes(inc) // 5)
    score = min(99, max(15, score))

    suggested = "Critical" if score >= 75 else "High" if score >= 50 else "Medium" if score >= 30 else "Low"
    recs: list[str] = []
    if inc.incident_type in ("Fire", "Explosion"):
        recs.append("Dispatch Fire and Medical response units immediately.")
    elif inc.incident_type == "Structural Collapse":
        recs.append("Deploy Heavy Rescue & Disaster Response structural team.")
    elif inc.incident_type in ("Medical Emergency", "Accident"):
        recs.append("Dispatch EMS Trauma unit and traffic containment.")
    else:
        recs.append("Dispatch nearest available unit for site assessment.")
    if inc.people_affected >= 15 or inc.structural_danger:
        recs.append("Prioritise immediate civilian evacuation.")
    if suggested == "Critical":
        recs.append("Notify senior coordinator & prepare backup unit.")

    return {"score": score, "suggestedSeverity": suggested, "recommendations": recs}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def find_potential_duplicates(db: Session, inc: Incident) -> list[dict[str, Any]]:
    candidates = (
        db.query(Incident)
        .filter(
            Incident.id != inc.id,
            Incident.merged_into_id.is_(None),
            Incident.status != "Resolved",
            Incident.incident_type == inc.incident_type,
        )
        .all()
    )
    matches = []
    for other in candidates:
        dist = haversine_km(inc.lat, inc.lng, other.lat, other.lng)
        if other.borough == inc.borough or dist <= 1.5:
            matches.append({"id": other.id, "complaint_id": other.complaint_id, "title": other.title, "distance_km": round(dist, 2)})
    return matches


def generate_complaint_id(db: Session) -> str:
    """Generates a unique sequential Complaint ID safe from row deletions."""
    max_id = db.query(func.max(Incident.id)).scalar() or 0
    candidate_num = max_id + 1
    while True:
        cid = f"CMP-2026-{candidate_num:03d}"
        exists = db.query(Incident.id).filter(Incident.complaint_id == cid).first()
        if not exists:
            return cid
        candidate_num += 1


def serialize_user(user: User, unit: Personnel | None = None) -> dict[str, Any]:
    titles = {
        "citizen": "Citizen Emergency Portal",
        "coordinator": "Command Center",
        "reporter": "Field Observer Portal",
        "responder": "Rescue Officer Portal",
    }
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "title": titles.get(user.role, "Operations Portal"),
        "personnel_id": user.personnel_id,
        "unit": serialize_personnel(unit) if unit else None,
        "created_at": user.created_at,
    }


def serialize_personnel(p: Personnel) -> dict[str, Any]:
    return {
        "id": p.id,
        "name": p.name,
        "department": p.department,
        "role_type": p.role_type,
        "team_size": p.team_size,
        "vehicle": p.vehicle,
        "radio_channel": p.radio_channel,
        "status": p.status,
        "active_incident_id": p.active_incident_id,
        "borough": p.borough,
        "lat": p.lat,
        "lng": p.lng,
    }


def serialize_incident(
    inc: Incident,
    unit: Personnel | None,
    include_sensitive: bool = True,
    include_logs: bool = True,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": inc.id,
        "complaint_id": inc.complaint_id,
        "title": inc.title,
        "incident_type": inc.incident_type,
        "severity": inc.severity,
        "verified": inc.verified,
        "borough": inc.borough,
        "location_text": inc.location_text,
        "description": inc.description,
        "people_affected": inc.people_affected,
        "potential_injuries": inc.potential_injuries,
        "structural_danger": inc.structural_danger,
        "status": inc.status,
        "source_type": inc.source_type,
        "verifying_authority": inc.verifying_authority,
        "assigned_department": inc.assigned_department,
        "official_contact": inc.official_contact,
        "duplicate_count": inc.duplicate_count,
        "reported_at": inc.reported_at,
        "verified_at": inc.verified_at,
        "dispatched_at": inc.dispatched_at,
        "accepted_at": inc.accepted_at,
        "on_scene_at": inc.on_scene_at,
        "resolved_at": inc.resolved_at,
        "resolution_notes": inc.resolution_notes,
        "media_url": inc.media_url,
        "reporter_name": inc.reporter_name,
        "waiting_minutes": compute_waiting_minutes(inc),
        "priority_score": compute_priority_score(inc),
    }

    if include_sensitive:
        data.update(
            {
                "lat": inc.lat,
                "lng": inc.lng,
                "assigned_personnel_id": inc.assigned_personnel_id,
                "assigned_unit_name": unit.name if unit else None,
                "assigned_unit": {
                    "id": unit.id,
                    "name": unit.name,
                    "department": unit.department,
                    "team_size": unit.team_size,
                    "vehicle": unit.vehicle,
                    "radio_channel": unit.radio_channel,
                    "status": unit.status,
                }
                if unit
                else None,
                "ai_assessment": generate_ai_assessment(inc),
                "logs": [
                    {"id": l.id, "actor_name": l.actor_name, "action": l.action, "details": l.details, "created_at": l.created_at}
                    for l in inc.logs
                ]
                if include_logs
                else [],
            }
        )
    else:
        data["assigned_unit_name"] = unit.name if unit else None
    return data


def seed_database(db: Session) -> None:
    if db.query(User).count() > 0:
        return

    now = datetime.now(timezone.utc)

    def ago(mins: int) -> str:
        return (now - timedelta(minutes=mins)).isoformat()

    personnel_rows = [
        Personnel(id=1, name="Commander 01 (J. Storm)", department="Fire", role_type="Commander", team_size=6, vehicle="Engine 18 · High-Rise Thermal Unit", radio_channel="TAC-01", status="On Operation", active_incident_id=1, borough="Manhattan", lat=40.7580, lng=-73.9855),
        Personnel(id=2, name="Unit 04 (EMS Alpha)", department="Medical", role_type="Rescue Unit", team_size=4, vehicle="Ambulance 402 · Trauma & Triage", radio_channel="MED-04", status="Available", active_incident_id=None, borough="Brooklyn", lat=40.6892, lng=-73.9857),
        Personnel(id=3, name="Unit 07 (ESU Bravo)", department="Police", role_type="Rescue Unit", team_size=5, vehicle="ESU Truck 7 · Heavy Extraction", radio_channel="OPS-07", status="En Route", active_incident_id=2, borough="Manhattan", lat=40.7527, lng=-73.9772),
        Personnel(id=4, name="Commander 02 (B. Grimm)", department="Disaster Response", role_type="Commander", team_size=8, vehicle="Baxter Heavy Rescue 2 · Shoring Rig", radio_channel="CMD-02", status="Available", active_incident_id=None, borough="Brooklyn", lat=40.7033, lng=-73.9881),
        Personnel(id=5, name="Unit 09 (Ladder 18)", department="Fire", role_type="Rescue Unit", team_size=6, vehicle="Tower Ladder 18 · Aerial 95ft", radio_channel="TAC-09", status="On Leave", active_incident_id=None, borough="Bronx", lat=40.8296, lng=-73.9262),
        Personnel(id=6, name="Unit 12 (Shield Hazmat)", department="Disaster Response", role_type="Rescue Unit", team_size=5, vehicle="Hazmat Containment Van 12", radio_channel="HAZ-12", status="Available", active_incident_id=None, borough="Queens", lat=40.7421, lng=-73.8492),
        Personnel(id=7, name="Unit 15 (Harbor Rescue)", department="Medical", role_type="Rescue Unit", team_size=4, vehicle="Marine Medic 15 · Rapid Response", radio_channel="MED-15", status="Available", active_incident_id=None, borough="Staten Island", lat=40.6437, lng=-74.0759),
    ]
    db.add_all(personnel_rows)
    db.flush()

    users = [
        User(id=1, username="coordinator", email="reed@baxterops.nyc", full_name="Reed Richards", role="coordinator", password_hash=hash_password("pass123"), personnel_id=None, is_active=True, created_at=now.isoformat()),
        User(id=2, username="reporter", email="peter@dailybugle.nyc", full_name="Peter Parker", role="reporter", password_hash=hash_password("pass123"), personnel_id=None, is_active=True, created_at=now.isoformat()),
        User(id=3, username="responder", email="johnny@fdny.nyc", full_name="Johnny Storm", role="responder", password_hash=hash_password("pass123"), personnel_id=1, is_active=True, created_at=now.isoformat()),
    ]
    db.add_all(users)
    db.flush()

    incidents = [
        Incident(
            id=1, complaint_id="CMP-2026-001", title="Midtown Skyscraper Five-Alarm Blaze", incident_type="Fire",
            severity="Critical", verified=True, borough="Manhattan", location_text="350 5th Ave, Midtown Manhattan",
            lat=40.7484, lng=-73.9857, description="Rapidly spreading electrical fire on floors 18-24; heavy smoke trapping occupants on upper levels.",
            people_affected=45, potential_injuries=12, structural_danger=True, status="In Progress", source_type="Citizen",
            reporter_name="Citizen Report", verifying_authority="Reed Richards (Coordinator)", assigned_department="Fire",
            assigned_personnel_id=1, official_contact=DEPARTMENT_CONTACTS["Fire"], duplicate_count=2,
            reported_at=ago(38), verified_at=ago(34), dispatched_at=ago(31), accepted_at=ago(29), on_scene_at=ago(21),
        ),
        Incident(
            id=2, complaint_id="CMP-2026-002", title="Subway Transformer Explosion at Grand Central", incident_type="Explosion",
            severity="Critical", verified=True, borough="Manhattan", location_text="89 E 42nd St, Grand Central Terminal",
            lat=40.7527, lng=-73.9772, description="High-voltage arc blast in concourse B; power outage and multiple commuters injured.",
            people_affected=60, potential_injuries=18, structural_danger=True, status="Dispatched", source_type="Situation Reporter",
            reporter_name="Peter Parker (Field Observer)", verifying_authority="Reed Richards (Coordinator)", assigned_department="Police",
            assigned_personnel_id=3, official_contact=DEPARTMENT_CONTACTS["Police"], duplicate_count=1,
            reported_at=ago(22), verified_at=ago(19), dispatched_at=ago(16), accepted_at=ago(14),
        ),
        Incident(
            id=3, complaint_id="CMP-2026-003", title="DUMBO Warehouse Partial Roof Collapse", incident_type="Structural Collapse",
            severity="Critical", verified=False, borough="Brooklyn", location_text="55 Water St, DUMBO, Brooklyn",
            lat=40.7033, lng=-73.9881, description="Unsupported truss gave way during construction; 8 workers unaccounted for.",
            people_affected=14, potential_injuries=8, structural_danger=True, status="Reported", source_type="Citizen",
            reporter_name="Citizen Report", reported_at=ago(17),
        ),
        Incident(
            id=4, complaint_id="CMP-2026-004", title="Queens Blvd Multi-Vehicle Collision & Gas Leak", incident_type="Accident",
            severity="High", verified=True, borough="Queens", location_text="90-15 Queens Blvd, Elmhurst",
            lat=40.7343, lng=-73.8698, description="Delivery truck struck utility valve; fuel spill and two lanes blocked.",
            people_affected=25, potential_injuries=3, structural_danger=False, status="Under Review", source_type="Situation Reporter",
            reporter_name="Peter Parker (Field Observer)", verifying_authority="Reed Richards (Coordinator)",
            reported_at=ago(18), verified_at=ago(12),
        ),
        Incident(
            id=5, complaint_id="CMP-2026-005", title="Harlem River Flash Flooding", incident_type="Natural Disaster",
            severity="Medium", verified=False, borough="Bronx", location_text="Major Deegan Expy & E 138th St",
            lat=40.8116, lng=-73.9296, description="Storm surge and blocked drains causing 2ft standing water; two vehicles stalled.",
            people_affected=5, potential_injuries=0, structural_danger=False, status="Reported", source_type="Citizen",
            reporter_name="Citizen Report", reported_at=ago(150),
        ),
        Incident(
            id=6, complaint_id="CMP-2026-006", title="Staten Island Ferry Terminal Medical Aid", incident_type="Medical Emergency",
            severity="Low", verified=True, borough="Staten Island", location_text="1 Bay St, St. George Terminal",
            lat=40.6433, lng=-74.0736, description="Minor smoke inhalation treated on site; crowd cleared safely.",
            people_affected=2, potential_injuries=2, structural_danger=False, status="Resolved", source_type="Citizen",
            reporter_name="Citizen Report", verifying_authority="Reed Richards (Coordinator)", assigned_department="Medical",
            assigned_personnel_id=7, official_contact=DEPARTMENT_CONTACTS["Medical"],
            reported_at=ago(140), verified_at=ago(136), dispatched_at=ago(133), accepted_at=ago(131), on_scene_at=ago(122), resolved_at=ago(95),
            resolution_notes="All patients treated on site; terminal operations normal.",
        ),
    ]
    db.add_all(incidents)
    db.flush()

    logs = [
        IncidentLog(incident_id=1, actor_name="Citizen Portal", action="Submitted", details="Complaint CMP-2026-001 logged.", created_at=ago(38)),
        IncidentLog(incident_id=1, actor_name="Reed Richards (Coordinator)", action="Verified & Dispatched", details="Verified Critical severity. Dispatched Commander 01 (Fire).", created_at=ago(31)),
        IncidentLog(incident_id=1, actor_name="Commander 01 (J. Storm)", action="Accepted", details="Assignment acknowledged; Engine 18 rolling.", created_at=ago(29)),
        IncidentLog(incident_id=1, actor_name="Commander 01 (J. Storm)", action="In Progress", details="On scene containing floors 18-24; stairwells being cleared.", created_at=ago(21)),
        IncidentLog(incident_id=2, actor_name="Peter Parker (Field Observer)", action="Submitted", details="Verified field report logged.", created_at=ago(22)),
        IncidentLog(incident_id=2, actor_name="Reed Richards (Coordinator)", action="Dispatched", details="Assigned Unit 07 (ESU Bravo).", created_at=ago(16)),
        IncidentLog(incident_id=2, actor_name="Unit 07 (ESU Bravo)", action="Accepted", details="Assignment accepted; units en route via 42nd St.", created_at=ago(14)),
        IncidentLog(incident_id=6, actor_name="Unit 15 (Harbor Rescue)", action="Resolved", details="All patients treated on site; terminal operations normal.", created_at=ago(95)),
    ]
    db.add_all(logs)
    db.commit()


def reset_demo_database(db: Session) -> None:
    db.query(IncidentLog).delete()
    db.query(Incident).delete()
    db.query(User).delete()
    db.query(Personnel).delete()
    db.commit()
    seed_database(db)
