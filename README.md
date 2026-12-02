# Operation: Save New York — Emergency Response Coordination

**DEV OR DIE · Problem Statement 01** — A full-stack emergency intake, triage, dispatch, and live response coordination platform built with **FastAPI**, **SQLAlchemy** (SQLite WAL / PostgreSQL ready), **HS256 JWT authentication & RBAC**, **Server-Sent Events (SSE)**, and **Leaflet**.

## Quick Start (Windows)

Double-click **`launch.bat`** or run:

```powershell
.\.venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000 --reload
```

- **Web App:** http://127.0.0.1:8000
- **Interactive API Docs (Swagger):** http://127.0.0.1:8000/docs

## Architecture

- `main.py` — FastAPI app factory, CORS middleware, lifespan initialization, static SPA mount
- `backend/core/` — Configuration (`config.py`), HS256 JWT + PBKDF2 + RBAC (`security.py`), thread-safe SSE broadcaster (`events.py`)
- `backend/routers/` — Modular routers: `auth.py`, `public.py`, `incidents.py`, `personnel.py`, `analytics.py`, `events.py`
- `backend/models.py` & `backend/schemas.py` & `backend/services.py` — SQLAlchemy ORM, Pydantic v2 validation, AI threat scoring, Smart Priority Score, Haversine duplicate detection
- `frontend/` — Role-aware UI (Citizen Portal, Coordinator Command Center, Field Observer, Rescue Officer, Live NYC Map, Analytics, Activity Log, True-Black Dark Mode & Google/Apple SSO)
- `docs/` — Project documentation, abstract, feature catalog, code study guide, and interview master pack
- `tests/` — Automated FastAPI + SQLAlchemy integration tests (`tests/test_fastapi.py`)

## Demo Accounts (Sign In or Register New Accounts in the UI)

| Role | Username | Password | Capabilities |
| :--- | :--- | :--- | :--- |
| **Command Coordinator** | `coordinator` | `pass123` | AI triage approval, atomic team assignment (409 double-booking guard), duplicate merge, team onboarding, analytics & activity log |
| **Field Observer** | `reporter` | `pass123` | Submit pre-verified field observations, edit casualty counts & situation details, post operational notes |
| **Rescue Officer** | `responder` | `pass123` | Confirm missions and progress live rescue work (`Team Assigned` → `Confirmed by Team` → `On the Way` → `Arrived at Location` → `Rescue in Progress` → `Resolved`), toggle availability |
| **Public Citizen** | *(No login needed)* | — | One-tap SOS reporting (GPS + photo/video), Complaint ID tracking, Recently Added Reports, and Live NYC Public Map |

## Run Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_fastapi.py -v
```
