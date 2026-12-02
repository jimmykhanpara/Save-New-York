# Team Work Distribution — Operation: Save New York (4 Members)

This project is structured so **4 team members** can own distinct, non-overlapping modules and integrate cleanly through documented REST API contracts.

---

## Member 1: Backend Core, Database & Role-Based Auth
**Owned Files:**
- `backend/db.py`
- `app.py` (HTTP/SSE server setup)
- Auth & Team endpoints in `backend/routes.py`

**Responsibilities:**
1. SQLite schema (`users`, `teams`, `incidents`, `incident_logs`) & thread-safe DB helper.
2. PBKDF2-HMAC-SHA256 password hashing & HMAC-signed Bearer tokens.
3. Role-Based Access Control (RBAC) for **Reporter**, **Coordinator**, and **Responder**.
4. Realistic NYC seed data (Fantastic Four + FDNY/NYPD teams, demo accounts, active NYC emergencies).
5. Team availability endpoints (`GET /api/teams`, `PATCH /api/teams/<id>/status`).

---

## Member 2: Triage, Smart Priority, Duplicate Engine & Lifecycle API
**Owned Files:**
- `backend/triage.py`
- Incident lifecycle & analytics endpoints in `backend/routes.py`
- `tests/test_api.py`

**Responsibilities:**
1. **Smart Priority Score** algorithm (Severity base + People Affected + Wait-Time escalation + Duplicate boost).
2. **Duplicate Detection** (matching active incidents by type, borough, Haversine distance ≤ 1.5 km, and 6-hour window) and **Merge** endpoint (`POST /api/incidents/<id>/merge`).
3. **Dispatch & Status State Machine** (`Reported → Dispatched → In Progress → Resolved`) with automatic team `Busy`/`Free` synchronization and double-booking prevention.
4. **Analytics Aggregation** (`GET /api/analytics`: avg dispatch/resolution times, borough hotspots, severity & type counts).

---

## Member 3: Command Center UI, Incident Reporting & Priority Board
**Owned Files:**
- `static/index.html`
- `static/styles.css`
- `static/js/api.js`
- `static/js/board.js`

**Responsibilities:**
1. Responsive dark tactical UI (`styles.css`) with colour-coded severity levels (`Critical`, `High`, `Medium`, `Low`).
2. Role-Based Sign-In modal + one-click demo role switcher.
3. **Incident Reporting Form** (type, severity, borough, location, people affected, description).
4. **Priority Board** separating **Critical & High Priority** from **Routine & Resolved**, with search & multi-filter bar.
5. **Incident Detail & Dispatch Modal** (triage override, team assignment, status progression, duplicate merge button, and audit log).

---

## Member 4: Live NYC Map, Real-Time Alerts & Analytics Dashboard
**Owned Files:**
- `static/js/map_analytics.js`
- Real-time SSE integration (`EventBroadcaster` in `backend/routes.py` + `initSSE` in `static/js/api.js`)

**Responsibilities:**
1. **Interactive NYC Map** using Leaflet + OpenStreetMap (colour-coded incident pins + response team bases, clickable popups) with an automatic offline fallback view.
2. **Real-Time Alerts** via Server-Sent Events (`/api/events`): live connection indicator, pulsing Critical Alert banner, and toast notifications.
3. **Analytics Dashboard**: visual bar charts for NYC Borough hotspots, Severity breakdown, Incident Types, and operational response time KPIs.

---

## Integration & Demo Flow (For Judges)
1. **Start Server:** `python app.py` → open `http://127.0.0.1:8000`
2. **Step 1 (Report):** Sign in as **Reporter (Peter Parker)** → click `+ Report Incident` → submit a `Critical` fire in Manhattan → observe the **Real-Time Critical Alert Banner** and **Smart Priority Score** auto-ranking it at the top.
3. **Step 2 (Triage & Duplicate Merge):** Sign in as **Coordinator (Reed Richards)** → open an incident with a duplicate warning → merge or override severity.
4. **Step 3 (Assign):** Dispatch a `Free` team (e.g., `Thing Heavy Rescue`) → team immediately switches to `Busy`.
5. **Step 4 & 5 (Track & Resolve):** Switch to **Responder (Johnny Storm)** → move status `In Progress` → `Resolved` → team automatically becomes `Free` again, and **Analytics** updates live.
