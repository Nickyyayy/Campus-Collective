# Swiggy Campus Collective — Stage 2: Group Intelligence

A local, student-built campus group food-ordering prototype built with **React + TypeScript + Vite**, **FastAPI + SQLAlchemy + SQLite**, and a **C++17 / pybind11** computation engine (with a 100%-parity Python fallback when a native 64-bit C++ toolchain is not installed).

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

### 2. Optional: Build the C++17 pybind11 Extension (`campus_engine`)
The backend automatically uses the compiled `campus_engine` C++17 extension when present and transparently falls back to `backend/cpp_bridge.py` (`engine_backend: "python_fallback"`) when not compiled.

**Prerequisites (Windows 64-bit matching your Python architecture):**
- CMake >= 3.16 (`pip install cmake` or system CMake)
- A 64-bit C++17 compiler matching 64-bit Python (Visual Studio Build Tools MSVC `cl.exe` or 64-bit MinGW-w64)
- `pybind11` (`pip install pybind11`)

```powershell
# Install CMake & pybind11 into .venv
.\.venv\Scripts\pip.exe install pybind11 cmake

# Configure and build the Python extension + standalone C++ unit test
$pybindDir = .\.venv\Scripts\python.exe -c "import pybind11; print(pybind11.get_cmake_dir())"
cmake -S cpp_engine -B cpp_engine/build -Dpybind11_DIR="$pybindDir" -DPython_EXECUTABLE="$PWD\.venv\Scripts\python.exe"
cmake --build cpp_engine/build --config Release

# Run standalone C++ unit tests
.\cpp_engine\build\Release\test_campus_engine.exe
```

If you only have MinGW `g++` (e.g., 32-bit `mingw32`) without MSVC/MinGW-w64, you can still compile and run the standalone C++ unit tests directly while FastAPI runs on `python_fallback`:

```powershell
g++ -std=c++1z -Wall -Wextra -I cpp_engine cpp_engine/engine.cpp cpp_engine/test_engine.cpp -o cpp_engine/test_campus_engine.exe
.\cpp_engine\test_campus_engine.exe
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
npm install
npm run dev
```

*(If PowerShell ExecutionPolicy blocks `npm.ps1`, run `npm.cmd install` and `npm.cmd run dev`.)*

### 5. Run Automated Tests & Frontend Build
```powershell
# Backend tests (Stage 1 + Stage 2, uses isolated temporary SQLite test DB)
.\.venv\Scripts\python.exe -m pytest -v

# Frontend TypeScript check + Vite production bundle
cd frontend
npm.cmd run build
```

## Implemented Through Stage 2
- **Stage 1 Collective Ordering:** 16-table SQLite schema (`PRAGMA foreign_keys=ON`, integer paise), demo accounts, `TEMPORARY` & `PERMANENT` groups, shared cart with item attribution & integer-paise splits, order preview with dietary/allergy checks, simulated checkout, and order history.
- **Group Food Memory (`backend/food_memory.py`, `FoodMemory.tsx`):** Rebuildable summary from completed permanent-group orders only (cuisines, dishes, repeated restaurants, spending stats, meal timings, recent choices, repetition indicators). Temporary groups never retain memory; cancelled/incomplete orders are ignored.
- **Budget Intelligence (`backend/budget.py`):** Period-aware completed spending, average completed order cost, spending trend comparison, per-member projected share, and cart affordability warnings.
- **C++17 Computation Engine (`cpp_engine/`, `backend/cpp_bridge.py`):** Budget feasibility, preference matching (hard allergy/dietary exclusions + dislikes), composite ranking with variety/repetition penalties, and item/equal splits.
- **Group Recommendation Engine (`backend/recommendations.py`, `GroupRoom.tsx`):** Enforces manual first order (`NOT_ENOUGH_HISTORY`) for permanent groups with 0 completed orders, memory-aware recommendations from order 2 onward, current-member-only recommendations for temporary groups, and optional LLM explanation validation (`backend/ai_service.py`).

## Deferred to Stage 3 (Known Limitations)
- Simulated collective rewards/milestones (`GET /api/v1/groups/{group_id}/rewards` remains a stub).
- Stage 3 end-to-end demo reset scripts, final UI polish, and competition demo guide.
- Live Swiggy menus, real payment processing, and production auth remain out of scope for this local prototype.
