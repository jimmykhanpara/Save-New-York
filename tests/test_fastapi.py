"""Comprehensive FastAPI + SQLAlchemy integration tests for Operation: Save New York."""

import os
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

_tmp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_tmp_dir.name) / 'test_fastapi.db').as_posix()}"

from main import app  # noqa: E402


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


ROLE_PINS = {
    "coordinator": "4101",
    "reporter": "4202",
    "responder": "4303",
}


def _login(client: TestClient, username: str, password: str = "pass123", role_pin: str | None = None) -> str:
    pin = role_pin if role_pin is not None else ROLE_PINS.get(username)
    payload = {"username": username, "password": password}
    if pin:
        payload["role_pin"] = pin
    res = client.post("/api/auth/login", json=payload)
    assert res.status_code == 200
    body = res.json()
    assert "access_token" in body and "token" in body
    return body["token"]


def test_health_public_and_rbac_isolation():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["database"] == "connected"

        # Unauthenticated users cannot access private operational endpoints
        assert client.get("/api/incidents").status_code == 401
        assert client.get("/api/personnel").status_code == 401
        assert client.get("/api/analytics").status_code == 401
        assert client.get("/api/audit").status_code == 401

        # Citizen submits an emergency without logging in
        create_res = client.post(
            "/api/incidents",
            json={
                "title": "Battery Park Tunnel Fire",
                "incident_type": "Fire",
                "severity": "Critical",
                "borough": "Manhattan",
                "location_text": "Battery Park Underpass",
                "description": "Vehicle fire blocking northbound lane.",
                "people_affected": 20,
                "potential_injuries": 4,
                "structural_danger": True,
            },
        )
        assert create_res.status_code == 201
        cid = create_res.json()["incident"]["complaint_id"]
        assert cid.startswith("CMP-2026-")
        assert "assigned_unit" not in create_res.json()["incident"]

        # Public tracking hides GPS and internal radio/logs
        track_res = client.get(f"/api/incidents/track/{cid}")
        assert track_res.status_code == 200
        tracked = track_res.json()["incident"]
        assert tracked["complaint_id"] == cid
        assert "assigned_unit" not in tracked
        assert "lat" not in tracked

        pub = client.get("/api/public/overview")
        assert pub.status_code == 200
        assert len(pub.json()["incidents"]) >= 6


def test_registration_profile_logout_and_role_permissions():
    with TestClient(app) as client:
        # Staff login fails without role PIN or with wrong role PIN
        assert client.post("/api/auth/login", json={"username": "coordinator", "password": "pass123"}).status_code == 403
        assert client.post(
            "/api/auth/login",
            json={"username": "coordinator", "password": "pass123", "role_pin": "9999"},
        ).status_code == 403

        # Staff registration requires valid role PIN; citizen requires none
        assert client.post(
            "/api/auth/register",
            json={
                "username": "maya.lopez",
                "full_name": "Maya Lopez",
                "email": "maya@nyc.gov",
                "password": "securePassword99",
                "role": "reporter",
            },
        ).status_code == 403

        citizen_reg = client.post(
            "/api/auth/register",
            json={
                "username": "nyc.citizen1",
                "full_name": "NYC Citizen",
                "email": "citizen1@nyc.gov",
                "password": "securePassword99",
                "role": "citizen",
            },
        )
        assert citizen_reg.status_code == 201
        assert citizen_reg.json()["user"]["role"] == "citizen"

        # Citizen login succeeds without PIN
        assert client.post(
            "/api/auth/login",
            json={"username": "nyc.citizen1", "password": "securePassword99"},
        ).status_code == 200

        reg = client.post(
            "/api/auth/register",
            json={
                "username": "maya.lopez",
                "full_name": "Maya Lopez",
                "email": "maya@nyc.gov",
                "password": "securePassword99",
                "role": "reporter",
                "role_pin": ROLE_PINS["reporter"],
            },
        )
        assert reg.status_code == 201
        tok = reg.json()["token"]

        # Duplicate username rejected
        dup = client.post(
            "/api/auth/register",
            json={
                "username": "maya.lopez",
                "full_name": "Maya Two",
                "password": "securePassword99",
                "role": "reporter",
                "role_pin": ROLE_PINS["reporter"],
            },
        )
        assert dup.status_code == 409

        # Profile check & role restriction (reporter cannot triage or assign)
        me = client.get("/api/auth/me", headers=_auth_headers(tok))
        assert me.status_code == 200
        assert me.json()["user"]["username"] == "maya.lopez"

        forbidden = client.patch(
            "/api/incidents/3/triage",
            headers=_auth_headers(tok),
            json={"severity": "High", "people_affected": 10, "verified": True},
        )
        assert forbidden.status_code == 403

        # Logout revokes JWT token
        out = client.post("/api/auth/logout", headers=_auth_headers(tok))
        assert out.status_code == 200
        assert client.get("/api/auth/me", headers=_auth_headers(tok)).status_code == 401


def test_full_incident_workflow_personnel_and_merge():
    with TestClient(app) as client:
        coord_tok = _login(client, "coordinator")
        rep_tok = _login(client, "reporter")
        resp_tok = _login(client, "responder")

        # Create primary and duplicate incident
        r1 = client.post(
            "/api/incidents",
            json={
                "title": "SoHo Building Collapse",
                "incident_type": "Structural Collapse",
                "severity": "High",
                "borough": "Manhattan",
                "location_text": "120 Spring St",
                "description": "Facade collapse onto sidewalk.",
                "people_affected": 10,
            },
        )
        assert r1.status_code == 201
        inc_id = r1.json()["incident"]["id"]

        r2 = client.post(
            "/api/incidents",
            json={
                "title": "Spring St Brick Debris",
                "incident_type": "Structural Collapse",
                "severity": "Medium",
                "borough": "Manhattan",
                "location_text": "124 Spring St",
                "description": "Duplicate call from nearby cafe.",
                "people_affected": 12,
            },
        )
        assert r2.status_code == 201
        dup_id = r2.json()["incident"]["id"]

        # Reporter updates field details & adds note
        upd = client.patch(
            f"/api/incidents/{inc_id}",
            headers=_auth_headers(rep_tok),
            json={"people_affected": 15, "note": "Verified two lanes blocked."},
        )
        assert upd.status_code == 200
        assert upd.json()["incident"]["people_affected"] == 15

        # Coordinator merges duplicate
        mrg = client.post(
            f"/api/incidents/{inc_id}/merge",
            headers=_auth_headers(coord_tok),
            json={"source_incident_id": dup_id},
        )
        assert mrg.status_code == 200
        assert mrg.json()["incident"]["duplicate_count"] >= 2

        # Coordinator assigns unit #2
        assign_res = client.post(
            f"/api/incidents/{inc_id}/assign",
            headers=_auth_headers(coord_tok),
            json={"personnel_id": 2, "department": "Medical"},
        )
        assert assign_res.status_code == 200
        assert assign_res.json()["incident"]["status"] == "Dispatched"

        # Double-booking unit #2 fails with 409
        dup_assign = client.post(
            "/api/incidents/3/assign",
            headers=_auth_headers(coord_tok),
            json={"personnel_id": 2, "department": "Medical"},
        )
        assert dup_assign.status_code == 409

        # Responder accepts and resolves
        acc_res = client.patch(
            f"/api/incidents/{inc_id}/status",
            headers=_auth_headers(resp_tok),
            json={"status": "Accepted", "note": "Unit rolling."},
        )
        assert acc_res.status_code == 200
        assert acc_res.json()["incident"]["accepted_at"] is not None

        res_res = client.patch(
            f"/api/incidents/{inc_id}/status",
            headers=_auth_headers(resp_tok),
            json={"status": "Resolved", "note": "Site secured."},
        )
        assert res_res.status_code == 200
        assert res_res.json()["incident"]["status"] == "Resolved"

        # Unit #2 is Available again and Coordinator can register a new unit
        people = client.get("/api/personnel", headers=_auth_headers(coord_tok)).json()["personnel"]
        unit2 = next(p for p in people if p["id"] == 2)
        assert unit2["status"] == "Available"

        new_unit = client.post(
            "/api/personnel",
            headers=_auth_headers(coord_tok),
            json={
                "name": "Unit 21 (Ladder 9)",
                "department": "Fire",
                "role_type": "Rescue Unit",
                "team_size": 5,
                "vehicle": "Ladder Truck 9",
                "radio_channel": "TAC-21",
                "borough": "Manhattan",
            },
        )
        assert new_unit.status_code == 201


def test_analytics_audit_and_demo_reset():
    with TestClient(app) as client:
        coord_tok = _login(client, "coordinator")
        ana = client.get("/api/analytics?timeframe=all", headers=_auth_headers(coord_tok))
        assert ana.status_code == 200
        assert ana.json()["summary"]["total_incidents"] >= 6
        assert "by_department" in ana.json()

        aud = client.get("/api/audit?q=CMP-2026-001", headers=_auth_headers(coord_tok))
        assert aud.status_code == 200
        assert len(aud.json()["logs"]) >= 1

        rst = client.post("/api/admin/reset-demo", headers=_auth_headers(coord_tok))
        assert rst.status_code == 200
        assert rst.json()["status"] == "reset"


def test_live_map_api_and_media_upload():
    with TestClient(app) as client:
        # Upload a valid PNG evidence file
        up = client.post(
            "/api/incidents/upload",
            files={"file": ("evidence.png", b"\x89PNG\r\n\x1a\nfakeimgdata", "image/png")},
        )
        assert up.status_code == 200
        media_url = up.json()["media_url"]
        assert media_url.startswith("/uploads/")

        # Citizen submits residential incident with custom name and coordinates
        rep = client.post(
            "/api/incidents",
            json={
                "reporter_name": "Jimmy Resident",
                "title": "Residential Electrical Short",
                "incident_type": "Fire",
                "severity": "High",
                "borough": "Queens",
                "location_text": "42-10 Queens Blvd",
                "description": "Smoke in basement panel.",
                "people_affected": 4,
                "lat": 40.7432,
                "lng": -73.9221,
                "media_url": media_url,
            },
        )
        assert rep.status_code == 201
        cid = rep.json()["incident"]["complaint_id"]

        # Public live map includes residential pin + reporter name + allocated teams, without radio channels
        pub_map = client.get("/api/map/live")
        assert pub_map.status_code == 200
        data = pub_map.json()
        mine = next(i for i in data["incidents"] if i["complaint_id"] == cid)
        assert mine["reporter_name"] == "Jimmy Resident"
        assert mine["lat"] == 40.7432
        assert mine["media_url"] == media_url
        assert any(i["assigned_unit_name"] is not None for i in data["incidents"])
        assert len(data["dispatch_links"]) >= 1
        assert all("radio_channel" not in p for p in data["personnel"])

        # Authenticated staff map includes radio_channel
        coord_tok = _login(client, "coordinator")
        staff_map = client.get("/api/map/live", headers=_auth_headers(coord_tok)).json()
        assert all("radio_channel" in p for p in staff_map["personnel"])

        uploaded_path = Path(__file__).resolve().parent.parent / media_url.lstrip("/")
        if uploaded_path.exists():
            uploaded_path.unlink()

        # OAuth providers expose google and apple only (no gmail), and assign citizen role only
        providers = client.get("/api/auth/oauth/providers").json()["providers"]
        assert "google" in providers and "apple" in providers and "gmail" not in providers

        g_res = client.post(
            "/api/auth/oauth/complete",
            json={"provider": "google", "full_name": "Jimmy Patel", "email": "jimmy.oauth@gmail.com"},
        )
        assert g_res.status_code == 200
        assert g_res.json()["user"]["role"] == "citizen"
        assert "access_token" in g_res.json()

        a_res = client.post(
            "/api/auth/oauth/complete",
            json={"provider": "apple", "full_name": "Adarsh Patel", "email": "adarsh.apple@icloud.com"},
        )
        assert a_res.status_code == 200
        assert a_res.json()["user"]["role"] == "citizen"

        # Existing staff accounts cannot bypass PIN via OAuth
        staff_oauth = client.post(
            "/api/auth/oauth/complete",
            json={"provider": "google", "full_name": "Reed Richards", "email": "reed@baxterops.nyc"},
        )
        assert staff_oauth.status_code == 403
