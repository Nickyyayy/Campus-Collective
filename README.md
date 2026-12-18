# Swiggy Campus Collective — Stage 3 (Complete Local Prototype)

A local, student-built campus group food-ordering prototype built with **React + TypeScript + Vite**, **FastAPI + SQLAlchemy + SQLite**, and a **C++17 / pybind11** computation engine (with a 100%-parity Python fallback when a native 64-bit C++ toolchain is not built on the host).

> **Prototype Disclaimer:** All restaurants, menus, campus pickup points, demo student accounts, checkouts, and collective reward milestones are **simulated local prototype data**. There is no live Swiggy integration, no real payment gateway, no real monetary redemption, and no production authentication.

## Local Addresses
- **Frontend:** http://localhost:5173
- **Backend API:** http://localhost:8000
- **Swagger UI:** http://localhost:8000/docs

## Demo Student Accounts (Seeded)
Open two browser tabs (or two browser windows) to test multi-user group ordering side by side (`sessionStorage` keeps login per tab):
- `aarav` — Aarav Mehta (`VEG`, dislikes Mushrooms)
- `diya` — Diya Nair (`VEG`, allergy: `PEANUTS`)
- `rohan` — Rohan Verma (`NON_VEG`)
- `meera` — Meera Iyer (`VEGAN`, allergy: `DAIRY`)
- `kabir` — Kabir Singh (`NON_VEG`, allergy: `SHELLFISH`)

## Showcase Demo Groups (Seeded with `--reset` or `--with-demo-groups`)
- `H4CREW` — **Hostel H4 Dinner Crew** (`PERMANENT`, 3 completed orders: Group Food Memory `READY`, 2nd-order recommendations, 4/5 simulated milestones unlocked)
- `CSE1ST` — **CSE Freshers Lunch Club** (`PERMANENT`, 0 completed orders: demonstrates manual 1st-order `NOT_ENOUGH_HISTORY` lock)
- `LIBTMP` — **Library Exam Night Crew** (`TEMPORARY`, active 12h: current-member-only recommendations, no persistent memory)

See [docs/demo_guide.md](docs/demo_guide.md) for the complete live walkthrough.

## Windows PowerShell Setup

### 1. Backend Setup, Seed & Reset (Terminal 1)
From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env

# Option A: Full showcase dataset (catalog + 5 users + 3 demo groups)
python -m backend.seed --reset

# Option B: Idempotent catalog + 5 demo users only
python -m backend.seed

uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

**Reset & Reseed Commands (explicit CLI only; never runs automatically on startup):**
```powershell
python -m backend.seed                     # Idempotent catalog + users
python -m backend.seed --with-demo-groups  # Idempotently add H4CREW, CSE1ST, LIBTMP
python -m backend.seed --reset             # Wipe DB & reseed catalog + users + 3 demo groups
python -m backend.seed --reset --catalog-only  # Wipe DB & reseed catalog + users only
```

### 2. Optional: Build the C++17 pybind11 Extension (`campus_engine`)
The backend automatically uses the compiled `campus_engine` C++17 extension when present and transparently falls back to `backend/cpp_bridge.py` (`engine_backend: "python_fallback"`) when not compiled.

**Prerequisites (Windows 64-bit matching your Python architecture):**
- CMake >= 3.16 (`pip install cmake` or system CMake)
- A 64-bit C++17 compiler matching 64-bit Python (Visual Studio Build Tools MSVC `cl.exe` or 64-bit MinGW-w64)
- `pybind11` (`pip install pybind11`)

```powershell
.\.venv\Scripts\pip.exe install pybind11 cmake
$pybindDir = .\.venv\Scripts\python.exe -c "import pybind11; print(pybind11.get_cmake_dir())"
cmake -S cpp_engine -B cpp_engine/build -Dpybind11_DIR="$pybindDir" -DPython_EXECUTABLE="$PWD\.venv\Scripts\python.exe"
cmake --build cpp_engine/build --config Release
.\cpp_engine\build\Release\test_campus_engine.exe
```

### 3. Optional: LLM Explanations (`.env`)
By default `.env` sets `AI_PROVIDER=none`, using deterministic explanations. To enable optional LLM explanations for already-ranked candidates:

```env
AI_PROVIDER=gemini   # or openai
AI_API_KEY=your-key-here
```

If the API key is missing, the provider fails, or the LLM returns invalid candidate IDs, `backend/ai_service.py` safely falls back to deterministic explanations. Never commit `.env`.

### 4. Frontend Setup (Terminal 2)
In a second PowerShell terminal from the project root:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

*(If PowerShell allows `npm.ps1`, `npm install` and `npm run dev` also work.)*

### 5. Run Automated Tests & Frontend Build
```powershell
# Backend tests (Stage 1 + Stage 2 + Stage 3, isolated temporary SQLite test DB)
.\.venv\Scripts\python.exe -m pytest -v

# Frontend TypeScript check + Vite production bundle
cd frontend
npm.cmd run build
```

## Implemented Features (Stages 1–3)
- **Stage 1 — Collective Ordering:** 16-table SQLite schema (`PRAGMA foreign_keys=ON`, integer paise), demo accounts, `TEMPORARY` & `PERMANENT` groups, shared cart with item attribution & integer-paise splits, order preview with dietary/allergy checks, simulated checkout, and order history.
- **Stage 2 — Group Intelligence:**
  - **Group Food Memory (`backend/food_memory.py`, `FoodMemory.tsx`):** Rebuildable summary from completed permanent-group orders only.
  - **Budget Intelligence (`backend/budget.py`):** Period-aware spending (`ORDER`/`WEEKLY`/`MONTHLY`), trend analysis, per-member projected share, and affordability warnings.
  - **C++17 Computation Engine (`cpp_engine/`, `backend/cpp_bridge.py`):** Budget feasibility, preference matching, composite ranking with variety/repetition penalties, and item/equal splits.
  - **Group Recommendations (`backend/recommendations.py`, `GroupRoom.tsx`):** Manual 1st-order lock (`NOT_ENOUGH_HISTORY`) for permanent groups, memory-aware picks from order 2 onward, temporary current-member-only recs, and optional validated LLM explanations (`backend/ai_service.py`).
- **Stage 3 — Collective Rewards, Hardening & Polish:**
  - **Simulated Collective Rewards (`backend/rewards.py`):** 5 persistent group-level milestones (`First Collective Order`, `3 Completed Orders`, `5 Completed Orders`, `Staying Within Group Budget`, `Shared Table`) stored in `group_preferences`, strictly driven by `COMPLETED` orders, no duplicates, no real monetary redemption.
  - **Edge-Case Hardening:** Stale cart price drift detection & `POST /cart/sync-prices`, inactive assigned-member blocking & badges, atomic cart checkout transition preventing double-click duplicate orders, generic `CONTAINS_<ALLERGY>` & `GLUTEN_FREE` preview checks, and `EXPIRED`/`CLOSED` group guards across joins/cart/budget/recommendations/close.
  - **Repeatable Demo Data & UI Polish:** `--reset` / `--with-demo-groups` seeding CLI, in-app confirmation modals for destructive/important actions, temporary-group post-order close prompt, milestone progress bars, and `docs/demo_guide.md`.

## Honest Limitations
- Uses local SQLite, seeded demo restaurants/menus, demo login (`X-Demo-User-Id`), and simulated checkout/rewards — no live Swiggy API, real payments, or real coupons.
- On hosts without a 64-bit MSVC/MinGW-w64 + CMake toolchain, `backend/cpp_bridge.py` runs in `python_fallback` mode (100% logic parity with `cpp_engine/`).
- No real-time WebSocket push between tabs; use the in-page Refresh buttons when switching between tabs during a multi-user demo.
