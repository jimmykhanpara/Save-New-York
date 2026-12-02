# Operation: Save New York — Complete Interview Preparation & ChatGPT Learning Master Pack

> **Purpose of this file:** Give this entire file directly to **ChatGPT** (upload it or paste sections) to turn ChatGPT into an interactive project tutor and strict technical interviewer tailored 100% to **your actual codebase** — without guessing or making up frameworks you didn't use.
>
> **Project:** Operation: Save New York (`v2.1.0`) · Centralized NYC Emergency Intake, Rule-Scored Triage, Atomic Dispatch & Live Response Coordination
> **Team:** Quantum Rebels — **Leader:** Adarsh Patel (`20255005`) · **Members:** Jimmy (`20255046`), Vineet (`20255100`), Kamlesh (`20255044`)

---

## 0. Ready-to-Use Prompts for ChatGPT

### Prompt A — Deep Concept Tutor ("Teach me A to Z")
> "Read the attached `SaveNYC_ChatGPT_Interview_MasterPack.md`. I am on Team Quantum Rebels and this is our web development project. Teach me every layer step-by-step in simple language—starting from why we chose each technology, how a request travels from HTML/JS to FastAPI and SQLite, and quiz me with 2 questions after each topic before moving on. Stick strictly to the files, endpoints, and design choices documented in this file."

### Prompt B — Strict Technical Interviewer ("Grill me for viva / hackathon")
> "Act as a senior full-stack engineer conducting an interview / hackathon defense on the project described in `SaveNYC_ChatGPT_Interview_MasterPack.md`. Ask me one realistic technical, security, database, or architecture question at a time (starting easy and getting harder). Wait for my answer, grade what I got right or missed, explain the exact line/file rationale from this pack, and move to the next question."

### Prompt C — Quick "Why Did You Choose This Tech?" Pitch Prep
> "Using `SaveNYC_ChatGPT_Interview_MasterPack.md`, help me rehearse crisp 30-second spoken answers explaining: (1) Why FastAPI + SQLAlchemy instead of Flask/MongoDB, (2) Why Vanilla JS instead of React, (3) Why SSE instead of WebSockets/polling, and (4) What our biggest engineering safeguards are (RBAC redaction, 409 double-booking lock, PBKDF2 + JWT revocation)."

---

## 1. Complete Tech Stack & "Why We Used It" Matrix

In interviews, stating **what** you used gets 20% credit; explaining **why you chose it over alternatives** gets 80%.

| Layer | Technology Used (Exact Project Choice) | Alternatives Rejected | Why This Was Chosen (The "Main Factors") |
| :--- | :--- | :--- | :--- |
| **Web Framework / API** | **FastAPI** (`0.165.0`) on **Uvicorn** (`0.55.0`) + **Starlette** (`1.10.0`) | Flask, Django, Express.js | 1. **Native Async + Sync Support:** Needed async HTTP streaming for live **Server-Sent Events (`/api/events`)** while running standard synchronous SQLAlchemy queries cleanly.<br>2. **Automatic Validation & Docs:** Pydantic v2 validates request bodies automatically (`422` errors with exact field messages) and generates live Swagger docs at `/docs`.<br>3. **Dependency Injection (`Depends`):** Clean reusable security guards (`require_staff`, `require_coordinator`, `get_db`) applied directly on route signatures. |
| **Schema Validation** | **Pydantic v2** (`2.14.4`) + `pydantic_core` (`2.50.5`) | Manual `if/else` dictionary checks | Enforces strict `Literal` enums (e.g., `BoroughType`, `SeverityType`, `DepartmentType`), string lengths, regex (`^[a-zA-Z0-9_.-]+$`), and numeric bounds (`ge=1, le=50000` affected, lat `-90..90`) before business logic ever runs (`backend/schemas.py`). |
| **ORM & Database Layer** | **SQLAlchemy 2.x** (`2.1.9`) + **SQLite** (WAL mode) locally, **PostgreSQL**-ready (`DATABASE_URL`) | Raw `sqlite3` SQL strings, MongoDB (NoSQL) | 1. **Relational Integrity:** Incidents, Users, Personnel units, and Audit Logs (`IncidentLog`) have strict foreign-key links (`ForeignKey` + `ondelete="CASCADE"` / `SET NULL`)—relational SQL fits better than NoSQL.<br>2. **Atomic Transactions:** Double-booking prevention (`assign_unit`) and duplicate merging (`merge_incidents`) must commit multiple table updates atomically.<br>3. **Portability:** Reads `DATABASE_URL`; uses SQLite WAL for zero-setup local dev and auto-enables connection pooling (`pool_pre_ping`, `pool_size=10`, `max_overflow=20`) when pointed at PostgreSQL. |
| **Frontend UI** | **HTML5 + Modular Vanilla JS (`window.SaveNYC`) + CSS3** (`styles.css`) | React, Next.js, Angular, Tailwind build pipeline | 1. **Zero Build Complexity:** No `npm`, `webpack`, `vite`, or `node_modules`—FastAPI serves `frontend/` directly at `/` (`StaticFiles(..., html=True)`).<br>2. **Instant Startup:** Double-clicking `launch.bat` starts the entire app from one Python server.<br>3. **Clean Modular Separation:** State & API (`store.js`), UI controller (`app.js`), and Maps/Analytics (`map-analytics.js`) cleanly decoupled without framework overhead. |
| **Maps & Geospatial** | **Bundled Leaflet** (`frontend/vendor/leaflet/`) + **OpenStreetMap / Esri Tiles** + **Haversine Formula** (`math`) | Google Maps JS API, Mapbox SDK | 1. **Zero API Keys or Billing Limits:** Works immediately for any judge/reviewer.<br>2. **Offline Resilience:** Leaflet CSS/JS are vendored locally, tiles automatically fail over (`tileerror` -> Esri World Street Map), and if completely offline (`!window.L`), `map-analytics.js` renders an HTML card grid fallback.<br>3. **Server Math:** Duplicate distance calculation uses standard Python `math` (`haversine_km`, `r=6371.0`), avoiding heavy GIS extensions. |
| **Real-Time Sync** | **Server-Sent Events (`EventSource` + `/api/events`)** | `setInterval` Polling, WebSockets | 1. **Push vs Polling:** Polling wastes requests and delays Critical alerts; SSE pushes events the millisecond the database commits.<br>2. **Simpler than WebSockets:** Clients send commands over standard REST (`POST`/`PATCH`) and only need **one-way** live broadcasts from server to browser—SSE works over standard HTTP with automatic browser reconnect. |
| **Security & Auth** | **Python stdlib `hashlib` (`PBKDF2-HMAC-SHA256`), `hmac`, `secrets` + Custom RFC 7519 `HS256` JWT** | Plaintext/MD5 passwords, `PyJWT`/`passlib`/`bcrypt`, server HTML sessions | 1. **Zero Binary Extension Pain:** Many Python auth packages wrap C extensions that fail on Windows; stdlib crypto is built in, audited, and portable.<br>2. **Stateless + Revocable:** Supports `Authorization: Bearer <token>` on API calls, `?token=` on SSE `EventSource` (browsers can't set custom headers on `EventSource`), AND immediate server logout revocation via `_REVOKED_JTIS`. |
| **Testing** | **Pytest** (`9.2.0`) + **FastAPI `TestClient`** (`tests/test_fastapi.py`) | Manual Postman-only clicking | Automates 5 end-to-end integration tests covering RBAC isolation, token revocation, full dispatch workflow, `409` double-booking guard, analytics/audit/demo reset, and file upload + live map API against an isolated temporary SQLite database. |

---

## 2. Exact Project File Map & Responsibilities

When explaining architecture in an interview, walk cleanly from entrypoint to database to frontend:

* **`main.py`** — FastAPI factory (`create_app`), `lifespan` hook (binds async event loop to `BROADCASTER`, runs `Base.metadata.create_all`, runs `ensure_schema_migrations()`, seeds demo baseline if `users` is empty), configures CORS, mounts all 6 routers, mounts `/uploads`, mounts `frontend/` SPA at `/`.
* **`backend/core/config.py`** — Environment-driven settings: `BASE_DIR`, `FRONTEND_DIR`, `UPLOAD_DIR`, `APP_VERSION ("2.1.0")`, `DATABASE_URL`, `JWT_SECRET`, `JWT_EXPIRE_MINUTES (720)`, `DEMO_MODE (true)`, `CORS_ORIGINS`, `OAUTH_PROVIDERS`.
* **`backend/core/security.py`** — `hash_password` (120k PBKDF2-SHA256 + 16-byte salt), `verify_password` (constant-time `hmac.compare_digest`, backward compatible with 100k iterations), `create_access_token` / `decode_access_token` (HS256 JWT + `jti` + expiry), `revoke_token` (`_REVOKED_JTIS`), RBAC FastAPI dependencies (`get_optional_user`, `require_user`, `require_roles`, `require_staff`, `require_coordinator`).
* **`backend/core/events.py`** — `SSEBroadcaster` singleton (`BROADCASTER`): thread-safe queue broadcaster (`maxsize=100`) splitting `staff_payload` vs `public_payload`, bridging sync FastAPI threadpool routes into the async Uvicorn event loop via `loop.call_soon_threadsafe(...)`.
* **`backend/database.py`** — Creates SQLAlchemy `engine`; enables SQLite `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000`; configures PostgreSQL pooling if non-SQLite; applies additive migrations (`ensure_schema_migrations` checking `email`, `is_active`, `media_url`).
* **`backend/models.py`** — 4 SQLAlchemy ORM tables:
  1. `User` (`id`, `username`, `email`, `full_name`, `role`, `password_hash`, `personnel_id` FK, `oauth_provider`, `is_active`, `created_at`)
  2. `Personnel` (`id`, `name`, `department`, `role_type`, `team_size`, `vehicle`, `radio_channel`, `status`, `active_incident_id`, `borough`, `lat`, `lng`)
  3. `Incident` (`id`, `complaint_id`, `title`, `incident_type`, `severity`, `verified`, `borough`, `location_text`, `lat`, `lng`, `description`, `people_affected`, `potential_injuries`, `structural_danger`, `status`, `source_type`, `reporter_name`, `verifying_authority`, `assigned_department`, `assigned_personnel_id` FK, `official_contact`, `duplicate_count`, `merged_into_id`, timestamps `reported_at`/`verified_at`/`dispatched_at`/`accepted_at`/`on_scene_at`/`resolved_at`, `resolution_notes`, `media_url`) + composite index `ix_incidents_filter`
  4. `IncidentLog` (`id`, `incident_id` FK CASCADE, `actor_name`, `action`, `details`, `created_at`)
* **`backend/schemas.py`** — Pydantic v2 request schemas: `LoginRequest`, `RegisterRequest`, `ProfileUpdateRequest`, `IncidentCreateRequest`, `IncidentUpdateRequest`, `NoteCreateRequest`, `TriageRequest`, `AssignUnitRequest`, `StatusUpdateRequest`, `MergeRequest`, `PersonnelCreateRequest`, `PersonnelStatusRequest`.
* **`backend/services.py`** — Domain logic: `BOROUGH_COORDS`, `DEPARTMENT_CONTACTS`, `SEVERITY_WEIGHTS`, `compute_waiting_minutes`, `compute_priority_score`, `generate_ai_assessment`, `haversine_km`, `find_potential_duplicates`, `generate_complaint_id`, `serialize_user`, `serialize_personnel`, `serialize_incident` (with `include_sensitive`), `seed_database` (7 units, 3 users, 6 NYC incidents, 8 logs), `reset_demo_database`.
* **`backend/routers/public.py`** — Public/Map endpoints: `GET /api/health`, `GET /api/incidents/track/{complaint_id}`, `GET /api/public/overview`, `GET /api/map/live`.
* **`backend/routers/auth.py`** — Auth endpoints: `POST /api/auth/login`, `POST /api/auth/register`, `GET /api/auth/me`, `PATCH /api/auth/me`, `POST /api/auth/logout`, `GET /api/auth/oauth/providers`.
* **`backend/routers/incidents.py`** — Incident endpoints (10 routes): `GET/POST /api/incidents`, `POST /api/incidents/upload`, `GET/PATCH /api/incidents/{inc_id}`, `POST /api/incidents/{inc_id}/notes`, `PATCH /api/incidents/{inc_id}/triage`, `POST /api/incidents/{inc_id}/assign`, `PATCH /api/incidents/{inc_id}/status`, `POST /api/incidents/{inc_id}/merge`.
* **`backend/routers/personnel.py`** — Personnel endpoints: `GET /api/personnel`, `POST /api/personnel`, `PATCH /api/personnel/{person_id}/status`.
* **`backend/routers/analytics.py`** — Reporting & Admin: `GET /api/analytics`, `GET /api/audit`, `POST /api/admin/reset-demo`.
* **`backend/routers/events.py`** — `GET /api/events` SSE `StreamingResponse` (15s heartbeat, `no-cache`, `X-Accel-Buffering: no`).
* **`frontend/index.html`** — 7 tab views (`tab-citizen`, `tab-board`, `tab-personnel`, `tab-duty`, `tab-map`, `tab-analytics`, `tab-audit`), slide-over `#inspector-drawer`, floating SOS button (`#citizen-sos-btn`), 3 modals (`#auth-dialog`, `#add-unit-dialog`, `#report-dialog`).
* **`frontend/js/store.js`** — API wrapper (`apiRequest`), session persistence (`savenyc_api_token`, `savenyc_api_user`), citizen report history (`savenyc_my_reports`, last 15), `Promise.all` `syncAll()`, `uploadMedia`, `initSSE` + `reconnectSSE`.
* **`frontend/js/app.js`** — Role navigation (`NAV_BY_ROLE`), UI coalescer (`refreshUI`), Citizen tracker + Recent reports cards, Coordinator KPI/queue table, Personnel view, Officer Mission view (`renderDutyView`), Inspector drawer (`openIncidentDetail`), GPS detection, Auth & Demo forms, Theme switching (`applyTheme`).
* **`frontend/js/map-analytics.js`** — Leaflet dual-map rendering (`#nyc-map`, `#citizen-map`), dispatch polylines, pulsing Critical Red Alert markers, OSM/Esri Light & Dark tile switcher, offline fallback grid, Analytics horizontal bar charts, Audit Log table rendering.
* **`frontend/css/styles.css`** — CSS custom properties for Light vs True-Black Dark (`#050506`), mirror-glass modals/drawer (`backdrop-filter: blur(26px–28px)`), broken-glass polygonal `clip-path` toast notifications, cascading form animations, responsive breakpoints (`960px`, `780px`), `prefers-reduced-motion`.
* **`launch.bat` & `launch.ps1`** — Auto-creates `.venv` if missing, polls `/api/health` in the background so browser opens only when Uvicorn is ready, launches `uvicorn.exe main:app`.
* **`Dockerfile`** — `python:3.12-slim` container packaging `main.py`, `backend/`, `frontend/` on port `8000`.

---

## 3. Core Algorithms & Engineering "Main Factors" (Know These Cold)

### A. Smart Priority Score (`0–100`) — `services.py: compute_priority_score()`
Why we have it: Instead of sorting purely by newest or alphabetical order, active emergencies dynamically compete on 4 weighted factors:
- **Resolved?** -> Immediately returns `0` so finished cases drop below active emergencies.
- **Severity base:** `Critical = 50`, `High = 35`, `Medium = 20`, `Low = 10`
- **People Affected:** `min(25, round(max(1, people_affected) * 0.5))` (caps at 50 people = 25 pts)
- **Waiting-Time Aging:** `min(25, compute_waiting_minutes(inc) // 5)` (+1 point every 5 minutes waited, up to +25 pts -> prevents old Moderate emergencies from starving!)
- **Confirmed Duplicates:** `min(10, (max(1, duplicate_count) - 1) * 2)` (+2 pts per merged duplicate caller)
- Final score = `min(100, sev + people + wait + dups)`.

### B. Rule-Scored AI Threat Assessment (`15–99`) — `services.py: generate_ai_assessment()`
Why rule-scored instead of calling OpenAI/Gemini APIs directly:
- **Zero external latency or paid API failures during an emergency.**
- **Explainable:** Every point comes from an auditable weight:
  - Incident category base: `Explosion (28)`, `Structural Collapse (26)`, `Fire (24)`, `Medical Emergency (20)`, `Accident (18)`, `Natural Disaster (18)`, `Other Emergencies (14)`
  - People affected: `+ min(25, round(max(1, people_affected) * 0.6))`
  - Potential injuries: `+ min(20, max(0, potential_injuries) * 2)`
  - Structural danger flag: `+ 15` if `True`
  - Waiting time: `+ min(12, wait_mins // 5)`
  - Thresholds: `>=75 Critical`, `>=50 High`, `>=30 Medium`, `<30 Low`.
- **Human-in-the-loop:** Outputs `suggestedSeverity` and action bullets (`recommendations`), but the Coordinator stays accountable and clicks `Approve` or overrides manually (`PATCH /api/incidents/{id}/triage`).

### C. Haversine Duplicate Detection & Soft Merge — `services.py` & `incidents.py`
- Why Haversine (`haversine_km`): Earth is curved; simple Euclidean `(lat1 - lat2)` is inaccurate across latitudes/longitudes. Haversine calculates true great-circle distance (`r = 6371.0` km).
- Trigger condition (`find_potential_duplicates`): Unmerged (`merged_into_id IS NULL`), unresolved (`status != "Resolved"`), same `incident_type`, AND (`other.borough == inc.borough` OR `dist <= 1.5` km).
- Merge behavior (`POST /api/incidents/{inc_id}/merge`): Does **not** `DELETE` the duplicate row! Instead marks `source.merged_into_id = target.id` so raw report history isn't destroyed, adds `duplicate_count`, takes `max(people_affected)` and `max(potential_injuries)`, appends `[Merged CMP-...]: description`, frees any rescue unit assigned to `source`, and writes `"Merged Duplicate"` in `IncidentLog`.

### D. Double-Booking Lock & Automatic Unit Lifecycle — `incidents.py`
1. **Assign (`POST /api/incidents/{id}/assign`):** Checks `inc.status != "Resolved"` (`400`) and `unit.status == "Available" or unit.active_incident_id == inc.id` (`409 Conflict` if busy elsewhere). If reassigning from an older unit, resets the previous unit to `Available` (`active_incident_id = None`) in the same DB transaction!
2. **Field Status Progression (`PATCH /api/incidents/{id}/status`):** Progresses `Dispatched -> Accepted -> En Route -> On Scene -> In Progress -> Resolved`. Automatically stamps `accepted_at`, `on_scene_at`, `resolved_at`, keeps `Personnel.status` synced (`Assigned -> En Route -> On Scene -> On Operation`), and when marked **`Resolved`**, automatically releases the crew (`unit.status = "Available"`, `unit.active_incident_id = None`).
3. **Leave Lock (`PATCH /api/personnel/{id}/status`):** Returns `409 Conflict` if anyone tries to set an actively assigned crew `On Leave`.

---

## 4. End-to-End Request Lifecycle Flows (Walk-Through Examples)

### Flow 1: Citizen Emergency Report -> Map -> Live Broadcast
1. Citizen clicks floating **SOS** (`#citizen-sos-btn`) -> optional GPS click (`navigator.geolocation`) + optional file (`POST /api/incidents/upload` validates extension & `<= 10 MB`, saves random hex filename in `uploads/`).
2. Frontend `POST /api/incidents` sends JSON (`IncidentCreateRequest` validated by Pydantic v2).
3. `incidents.py: create_incident()` resolves coordinates (GPS or `BOROUGH_COORDS`), escalates default `Medium` to `High` if `structural_danger=True`, generates `CMP-2026-XXX`, creates `Incident` + `"Submitted"` `IncidentLog`, commits SQLite WAL transaction.
4. Backend runs `find_potential_duplicates()` and calls `BROADCASTER.publish(...)` splitting `staff_payload` (full data) vs `public_payload` (redacted data).
5. `EventSource` in every open browser receives `incident_update` (or `critical_alert` showing the red top alert banner) and triggers `refreshUI()` coalescer -> Citizens see the new card + `Your Report` badge (`savenyc_my_reports`) + live map pin immediately!

### Flow 2: Real-Time SSE Across Threads (`SSEBroadcaster`)
- Why tricky: FastAPI `def` route handlers run in a **worker threadpool**, while `/api/events` runs inside Uvicorn's **main `asyncio` event loop**. Directly calling `queue.put_nowait()` from another thread isn't thread-safe in `asyncio`!
- How we solved it (`backend/core/events.py`): On startup (`main.py`), `BROADCASTER.set_loop(asyncio.get_running_loop())` stores the main loop. Whenever any sync route calls `BROADCASTER.publish()`, it checks if it's already on `loop`; if on a threadpool thread, it schedules `_enqueue` safely using `loop.call_soon_threadsafe(...)`.

---

## 5. Deep Interview Questions & Strong Answers (With Trade-Offs)

### Tech Stack & Architecture Questions
1. **Q: Why did you choose FastAPI over Flask or Django?**
   * **Strong Answer:** We needed non-blocking async streaming for live Server-Sent Events (`/api/events`) alongside structured JSON APIs. FastAPI combines ASGI async support for SSE, automatic Pydantic v2 request validation (catching bad coordinates or invalid enums before DB access), clean `Depends()` RBAC injection (`require_coordinator`, `require_staff`), and built-in Swagger UI (`/docs`)—all lighter and faster to wire up than Django.
2. **Q: Why Vanilla JavaScript instead of React or Next.js? Isn't React standard?**
   * **Strong Answer:** Trade-off between tooling complexity and delivery speed. React requires Node, bundlers, transpilation, and CORS setup across dev servers. By organizing clean Vanilla JS modules (`store.js` API/state, `app.js` UI controller, `map-analytics.js` charts/maps) mounted directly by FastAPI, any team member or judge launches the entire full-stack app in one command (`launch.bat`) with zero Node build failures. For a much larger multi-team SPA with complex component reuse, React + Vite would be the next step—our backend `/api/*` is already 100% decoupled, so swapping the frontend to React wouldn't touch a single backend file.
3. **Q: Why SQLite instead of PostgreSQL or MongoDB? Does SQLite break under concurrent users?**
   * **Strong Answer:** MongoDB wasn't ideal because incidents, users, personnel, and cascading audit logs are strongly relational (`ForeignKey`, `ondelete="CASCADE"`, `SET NULL`) and require multi-table atomic dispatch transactions. Locally, SQLite gives zero-configuration persistence, and we specifically mitigated SQLite concurrency bottlenecks in `backend/database.py` by enabling `PRAGMA journal_mode=WAL` (Write-Ahead Logging so readers don't block writers), `PRAGMA foreign_keys=ON`, and `PRAGMA busy_timeout=5000`. Plus, changing one env var (`DATABASE_URL=postgresql://...`) automatically enables SQLAlchemy connection pooling (`pool_size=10`, `max_overflow=20`, `pool_pre_ping=True`).

### Security & RBAC Questions
4. **Q: Couldn't a user just un-hide Coordinator buttons in Browser DevTools and dispatch a team?**
   * **Strong Answer:** No. Frontend tab hiding (`NAV_BY_ROLE`) is only UX clarity. Every sensitive endpoint enforces server-side RBAC via JWT verification in `backend/core/security.py` (`require_staff`, `require_roles("coordinator", "responder")`, `require_coordinator`). Even if someone crafts a raw `curl` request, FastAPI returns `401 Unauthorized` (missing/invalid/revoked token) or `403 Forbidden` (wrong role), AND `serialize_incident(..., include_sensitive=False)` strips radio channels, internal logs, and AI notes from public JSON responses.
5. **Q: How are passwords stored and how does logout work with stateless JWTs?**
   * **Strong Answer:** Passwords use `PBKDF2-HMAC-SHA256` with `120,000` iterations and a unique 16-byte random salt (`secrets.token_hex(16)`), verified with constant-time `hmac.compare_digest` to prevent timing attacks. Tokens are RFC 7519 `HS256` JWTs with a unique `jti` ID. When a user hits `POST /api/auth/logout`, `revoke_token()` adds that `jti` to `_REVOKED_JTIS`, so subsequent requests with that token return `401` immediately instead of remaining valid until the 12-hour expiry.
   * **Senior Follow-Up ("What is the limitation of `_REVOKED_JTIS` in memory?"):** Honest engineering answer: Because `_REVOKED_JTIS` is an in-memory Python `set()`, revocations reset if the server restarts and wouldn't share across multiple server workers. In production scale-out, we would move `_REVOKED_JTIS` to Redis with TTL equal to remaining token `exp`.

### Concurrency, Logic & Edge-Case Questions
6. **Q: How do you prevent two coordinators from assigning the same ambulance at the same time?**
   * **Strong Answer:** In `POST /api/incidents/{inc_id}/assign`, we check `unit.status != "Available" and unit.active_incident_id != inc.id` and return HTTP `409 Conflict` if busy, updating both `Incident` and `Personnel` inside a single SQLAlchemy commit. (Senior upgrade note: under multi-process PostgreSQL at massive scale, we'd add `SELECT ... FOR UPDATE` row-level locking on the `Personnel` row inside the transaction.)
7. **Q: Why does `SSE` pass `?token=` in the URL instead of `Authorization: Bearer` header?**
   * **Strong Answer:** Browser native `window.EventSource` API does not support custom HTTP request headers (`Authorization`). So `get_optional_user()` in `security.py` checks `Authorization: Bearer` first (used by `fetch()`), and falls back to the `?token=` query parameter specifically for `/api/events`.
8. **Q: How did you handle Dark Mode without crashing/hanging the Leaflet map?**
   * **Strong Answer:** Applying CSS `filter: invert()` over continuously loading map raster tiles causes heavy browser repaint lag during theme switches. Instead, `map-analytics.js` defers tile swapping via `requestAnimationFrame` (`applyTheme`) and swaps cleanly between OpenStreetMap (Light) and native Esri `World_Dark_Gray_Base` + `World_Dark_Gray_Reference` tiles (Dark), keeping map rendering hardware-accelerated and zero-lag.
9. **Q: Why did Windows throw `DLL load failed while importing _cache_key_cy` on startup (`launch.bat`), and how is it fixed cleanly?**
   * **Strong Answer:** Windows Smart App Control / Application Control blocked compiled third-party Cython `.pyd` binaries inside SQLAlchemy's Windows wheel. SQLAlchemy explicitly includes full pure-Python fallback modules (`sqlalchemy/util/_has_cython.py`, `HAS_CYEXTENSION`). Reinstalling SQLAlchemy with `DISABLE_SQLALCHEMY_CEXT=1` (`pip install --no-binary sqlalchemy ...`) installs the official pure-Python wheel with zero `.pyd` DLLs, letting `uvicorn` and `pytest` run cleanly without weakening any Windows OS security policy.
10. **Q: What happens if two SSE updates arrive 10ms apart on the frontend?**
    * **Strong Answer:** Instead of running overlapping `fetch()` + DOM redraws that could finish out of order, `app.js` uses a promise coalescer (`refreshPromise` + `refreshQueued` inside `refreshUI()`): if a refresh is already running, subsequent triggers set `refreshQueued = true` and cleanly wait/re-run once after completion.

---

## 6. Quick API Cheat Sheet (For Fast Memorization)

| Method & Route | Auth / Role | Purpose |
| :--- | :--- | :--- |
| `GET /api/health` | Public | DB `SELECT 1` liveness check + version (`2.1.0`) |
| `GET /api/public/overview` | Public | Sanitized recent incidents & counts |
| `GET /api/incidents/track/{cid}` | Public | Live Citizen Complaint ID tracker (strips sensitive fields) |
| `GET /api/map/live` | Optional | Live coords, dispatch vectors, units (`radio_channel` staff-only) |
| `POST /api/incidents` | Optional | Submit emergency; auto-verifies if `reporter`/`coordinator` |
| `POST /api/incidents/upload` | Optional | Upload image/video (`<=10MB`) -> returns `/uploads/...` URL |
| `POST /api/auth/login`, `/register` | Public | Authenticate or create user -> returns `HS256` JWT |
| `GET/PATCH /api/auth/me`, `POST /logout` | Any Authenticated | Verify/update profile & password; revoke `jti` on logout |
| `GET /api/incidents`, `GET /{id}` | Staff (`coord`/`rep`/`resp`) | SQL filter/search/sort queue; full details + AI + duplicate list |
| `PATCH /api/incidents/{id}` | Coordinator / Reporter | Update live casualties/description/danger + `Field Update` log |
| `POST /api/incidents/{id}/notes` | Staff | Append `Ops Note` to timeline |
| `PATCH /api/incidents/{id}/triage` | Coordinator | Verify & override severity / affected count |
| `POST /api/incidents/{id}/assign` | Coordinator | Atomic unit dispatch (`409` double-booking lock) |
| `POST /api/incidents/{id}/merge` | Coordinator | Merge duplicate incident, boost count, free source unit |
| `PATCH /api/incidents/{id}/status` | Coordinator / Responder | Progress `Dispatched` -> `Resolved` (auto-frees unit on `Resolved`) |
| `GET /api/personnel`, `POST /`, `PATCH /{id}/status` | Staff / Coord / Coord+Resp | Monitor teams, onboard new unit, update readiness (`409` On-Leave guard) |
| `GET /api/analytics`, `GET /api/audit` | Staff | Timeframe KPIs/distributions & searchable audit history |
| `POST /api/admin/reset-demo` | Coord or `DEMO_MODE` | Restore baseline seed data (`7` units, `3` accounts, `6` incidents) |
| `GET /api/events` | Optional (role-scoped) | Persistent SSE live push stream with 15s keepalive heartbeats |
