# Swiggy Campus Collective — Stage 1: Foundation + Collective

A local, student-built campus group food-ordering prototype built with **React + TypeScript + Vite**, **FastAPI + SQLAlchemy + SQLite**, and a Stage 2-ready **C++17 / pybind11** skeleton.

> **Prototype Disclaimer:** All restaurants, menus, campus pickup points, demo student accounts, and checkouts are **simulated local prototype data**. There is no live Swiggy integration, no real payment gateway, and no production authentication.

## Local Addresses
- **Frontend:** http://localhost:5173
- **Backend API:** http://localhost:8000
- **Swagger UI:** http://localhost:8000/docs

## Demo Student Accounts (Seeded)
Open two browser tabs (or two browser windows) to test multi-user group ordering side by side:
- `aarav` — Aarav Mehta (`VEG`, dislikes Mushrooms)
- `diya` — Diya Nair (`VEG`, allergy: `PEANUTS`)
- `rohan` — Rohan Verma (`NON_VEG`)
- `meera` — Meera Iyer (`VEGAN`, allergy: `DAIRY`)
- `kabir` — Kabir Singh (`NON_VEG`, allergy: `SHELLFISH`)

## Windows PowerShell Setup

### 1. Backend Setup & Seed (Terminal 1)
From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m backend.seed
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

> Note: `python -m backend.seed` is idempotent and can be run multiple times without creating duplicate records.

### 2. Frontend Setup (Terminal 2)
In a second PowerShell terminal from the project root:

```powershell
cd frontend
npm install
npm run dev
```

*(If PowerShell ExecutionPolicy blocks `npm.ps1`, run `npm.cmd install` and `npm.cmd run dev`.)*

### 3. Run Automated Tests & Frontend Build
```powershell
# Backend tests (uses isolated temporary SQLite test DB)
.\.venv\Scripts\python.exe -m pytest -q

# Frontend TypeScript check + Vite production bundle
cd frontend
npm.cmd run build
```

## Implemented in Stage 1
- Complete 16-table SQLite schema (`PRAGMA foreign_keys=ON`, integer paise money fields).
- Demo login, profile retrieval, and food preferences/allergies/dislikes management.
- `TEMPORARY` and `PERMANENT` group creation, unique join codes, duplicate active membership prevention, and temporary group closing.
- Seeded demo restaurants, menus, and campus pickup points.
- Shared group cart with `added_by_user_id`, optional `assigned_member_id`, quantity updates, and backend item-based + equal-split calculations.
- Group budget setting, completed-order spending totals, remaining budget, and basic affordability warnings.
- Order preview with availability, pickup-point, budget, and active-member dietary/allergy validation.
- Simulated checkout creating persistent `orders`, `order_members`, and `spending_records`, plus group and dashboard order history.
- Stage 2 compatibility contracts (`/food-memory`, `/recommendations`, `/rewards`, `cpp_engine/` skeleton).

## Deferred to Stage 2 (Known Limitations)
- Group Food Memory aggregation and analytics (`FoodMemory.tsx` displays a Stage 1 placeholder).
- C++17 / pybind11 matching, ranking, and splitting engine compilation.
- Automated group meal recommendations (`POST /api/v1/groups/{group_id}/recommendations` enforces permanent-group first-order manual rule and returns `NOT_ENOUGH_HISTORY` / `NOT_IMPLEMENTED`).
- AI explanation adapter (`ai_service.py` stub) and simulated collective rewards (`GET /api/v1/groups/{group_id}/rewards`).
- Live Swiggy menus, real payment processing, and production auth (explicitly out of scope for this local prototype).
