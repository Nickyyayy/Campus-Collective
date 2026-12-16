# Swiggy Campus Collective — Architecture (Stage 2)

> **Prototype Notice:** Swiggy Campus Collective is a local, student-built prototype. It uses seeded restaurant/menu data, simulated checkout, local SQLite persistence, and demo login accounts. It is not connected to live Swiggy services or payment gateways.

## 1. System Overview

- **Frontend (`frontend/`)**: React + TypeScript + Vite single-page application running on `http://localhost:5173`.
  - `Dashboard.tsx`, `Groups.tsx`, `GroupRoom.tsx` (menus + recommendations + budget), `Cart.tsx` (splits + affordability + simulated checkout), `FoodMemory.tsx` (permanent group history & analytics).
- **Backend (`backend/`)**: Python + FastAPI + SQLAlchemy + Pydantic REST API running on `http://localhost:8000` (Swagger docs at `/docs`).
- **Database (`data/campus.db`)**: Local SQLite database with `PRAGMA foreign_keys=ON` and integer paise for all monetary values.
- **C++17 Computation Engine (`cpp_engine/` + `backend/cpp_bridge.py`)**: Pure computational module compiled via CMake + pybind11 (`campus_engine`), with an explicit 100%-parity Python fallback (`ENGINE_BACKEND = "python_fallback"`) when the native extension is not built on the host. C++ never touches SQLite or the network.

## 2. Backend Module Responsibilities

- `database.py`: SQLAlchemy engine, SQLite foreign-key pragma enforcement, session dependency, and schema initialization.
- `models.py`: 16-table SQLAlchemy ORM schema.
- `schemas.py`: Pydantic v2 request/response schemas shared across routes.
- `auth.py`: Local demo authentication (`POST /api/v1/auth/demo-login`, `GET /api/v1/users/me`, `PUT /api/v1/users/preferences`).
- `groups.py`: Group lifecycle (`TEMPORARY` and `PERMANENT`), unique join codes, membership preservation, and close rules.
- `cart.py`: Shared group cart, item attribution (`added_by_user_id`, `assigned_member_id`), and `cpp_bridge.calculate_member_splits` integration.
- `orders.py`: Seeded restaurants/menus/pickup points, order preview, simulated checkout, history, and automatic `rebuild_group_food_memory` trigger on completed permanent-group orders.
- `budget.py`: Group budget settings, period-aware completed-order spending totals, trend calculation, `cpp_bridge.check_budget_feasibility`, and affordability warnings.
- `food_memory.py`: Deterministic, idempotent Group Food Memory builder (`rebuild_group_food_memory`, `load_or_sync_group_food_memory`) and `GET /api/v1/groups/{group_id}/food-memory`.
- `cpp_bridge.py`: Loads compiled `campus_engine` (reporting `"cpp_pybind11"`) or transparently falls back to `"python_fallback"` with identical logic and integer-paise arithmetic.
- `recommendations.py`: Staged group recommendation pipeline (`POST /api/v1/groups/{group_id}/recommendations`) enforcing group eligibility, hard exclusions, budget filtering, C++ ranking, and optional LLM explanations.
- `ai_service.py`: Optional `openai`/`gemini` explanation adapter that strictly validates returned `menu_item_id`s against ranked candidates and falls back deterministically on missing keys, errors, or invalid IDs.
- `seed.py`: Idempotent demo data seeder.
- `main.py`: FastAPI entrypoint, CORS configuration, `/health`, and `/api/v1` router registration.

## 3. Core Product Rules Enforced in Backend

1. **Group Types & Eligibility**:
   - `TEMPORARY`: Single-meal group. Never creates or reads `group_food_memory`. Recommendations use currently active members' preferences/restrictions only.
   - `PERMANENT`: Recurring group. First order must be selected manually (`status: "NOT_ENOUGH_HISTORY"` when `completed_order_count == 0`). Completing order 1 builds `group_food_memory`; from order 2 onward, recommendations use memory + current active members.
2. **Completed Orders as Source of Truth**:
   - Only `Order.status == "COMPLETED"` rows feed `GroupFoodMemory` and budget spending totals. `CANCELLED` or `PENDING` orders are ignored.
   - `GroupFoodMemory` is deterministically rebuildable from `orders` and `cart_items`.
3. **Hard Safety Exclusions**:
   - Active members' allergies (`PEANUTS`, `DAIRY`, `SHELLFISH`, etc.) and dietary tags (`VEG`, `VEGAN`, `GLUTEN_FREE`) are hard exclusions applied before ranking. Historical preferences never override current restrictions.
4. **Monetary Integrity**:
   - All prices, budgets, totals, and member splits use integer paise (`100 paise = ₹1`).
5. **LLM Safety**:
   - The LLM never receives database access or generates new menu items; it only explains pre-ranked seeded candidate IDs and is strictly validated before returning.
