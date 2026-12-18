# Swiggy Campus Collective — Architecture (Stage 3)

> **Prototype Notice:** Swiggy Campus Collective is a local, student-built prototype. It uses seeded restaurant/menu data, simulated checkout, simulated collective rewards, local SQLite persistence, and demo login accounts. It is not connected to live Swiggy services or payment gateways.

## 1. System Overview

- **Frontend (`frontend/`)**: React + TypeScript + Vite single-page application running on `http://localhost:5173`.
  - `Dashboard.tsx`, `Groups.tsx`, `GroupRoom.tsx` (menus + recommendations + budget + simulated rewards), `Cart.tsx` (splits + price-drift sync + affordability + simulated checkout + confirmation modals), `FoodMemory.tsx` (permanent group history & analytics).
- **Backend (`backend/`)**: Python + FastAPI + SQLAlchemy + Pydantic REST API running on `http://localhost:8000` (Swagger docs at `/docs`).
- **Database (`data/campus.db`)**: Local SQLite database with `PRAGMA foreign_keys=ON` and integer paise for all monetary values.
- **C++17 Computation Engine (`cpp_engine/` + `backend/cpp_bridge.py`)**: Pure computational module compiled via CMake + pybind11 (`campus_engine`), with an explicit 100%-parity Python fallback (`ENGINE_BACKEND = "python_fallback"`) when the native extension is not built on the host. C++ never touches SQLite or the network.

## 2. Backend Module Responsibilities

- `database.py`: SQLAlchemy engine, SQLite foreign-key pragma enforcement, session dependency, and schema initialization.
- `models.py`: 16-table SQLAlchemy ORM schema.
- `schemas.py`: Pydantic v2 request/response schemas shared across routes.
- `auth.py`: Local demo authentication (`POST /api/v1/auth/demo-login`, `GET /api/v1/users/me`, `PUT /api/v1/users/preferences`).
- `groups.py`: Group lifecycle (`TEMPORARY` and `PERMANENT`), unique join codes, expiry sync, membership preservation, reward counts in summary lists, and close rules (`400` on `PERMANENT` or `EXPIRED`).
- `cart.py`: Shared group cart, item attribution (`added_by_user_id`, `assigned_member_id`), price-drift flags, inactive-assignee flags, `POST /cart/sync-prices`, and `cpp_bridge.calculate_member_splits` integration.
- `orders.py`: Seeded restaurants/menus/pickup points, order preview (availability, price drift, inactive assignee, generic `CONTAINS_<ALLERGY>` & `GLUTEN_FREE` dietary checks, budget warnings), atomic cart-to-order simulated checkout (prevents double-click duplicates), history, automatic `rebuild_group_food_memory`, and `sync_group_rewards`.
- `budget.py`: Group budget settings (`ACTIVE` groups only for updates), period-aware completed-order spending totals, trend calculation, `cpp_bridge.check_budget_feasibility`, and affordability warnings.
- `food_memory.py`: Deterministic, idempotent Group Food Memory builder (`rebuild_group_food_memory`, `load_or_sync_group_food_memory`) and `GET /api/v1/groups/{group_id}/food-memory`.
- `rewards.py`: Persistent simulated collective milestones (`FIRST_COLLECTIVE_ORDER`, `THREE_COMPLETED_ORDERS`, `FIVE_COMPLETED_ORDERS`, `WITHIN_GROUP_BUDGET`, `MULTI_MEMBER_SQUAD`) stored in `group_preferences` (`preference_key = "collective_rewards_v1"`).
- `cpp_bridge.py`: Loads compiled `campus_engine` (reporting `"cpp_pybind11"`) or transparently falls back to `"python_fallback"` with identical logic and integer-paise arithmetic.
- `recommendations.py`: Staged group recommendation pipeline (`POST /api/v1/groups/{group_id}/recommendations`) and rewards endpoint (`GET /api/v1/groups/{group_id}/rewards`).
- `ai_service.py`: Optional `openai`/`gemini` explanation adapter that strictly validates returned `menu_item_id`s against ranked candidates and falls back deterministically on missing keys, errors, or invalid IDs.
- `seed.py`: Idempotent demo seeder + explicit `--with-demo-groups` and `--reset` CLI (does not run on app startup).
- `main.py`: FastAPI entrypoint, CORS configuration, `/health` (`stage: 3`), and `/api/v1` router registration.

## 3. Core Product Rules Enforced in Backend

1. **Group Types & Eligibility**:
   - `TEMPORARY`: Single-meal group. Never creates or reads `group_food_memory`. Recommendations use currently active members' preferences/restrictions only. Closing cancels open carts and blocks joins/edits/budget updates/recommendations.
   - `PERMANENT`: Recurring group. First order must be selected manually (`status: "NOT_ENOUGH_HISTORY"` when `completed_order_count == 0`). Completing order 1 builds `group_food_memory`; from order 2 onward, recommendations use memory + current active members.
2. **Completed Orders as Source of Truth**:
   - Only `Order.status == "COMPLETED"` rows feed `GroupFoodMemory`, budget spending totals, and simulated collective rewards. `CANCELLED` or `PENDING` orders are ignored.
   - `GroupFoodMemory` is deterministically rebuildable from `orders` and `cart_items`.
3. **Hard Safety Exclusions**:
   - Active members' allergies (`PEANUTS`, `DAIRY`, `SHELLFISH`, or any `CONTAINS_<ALLERGY>` tag) and dietary tags (`VEG`, `VEGAN`, `GLUTEN_FREE`) are enforced both in recommendation ranking and in order preview/checkout. Historical preferences never override current restrictions.
4. **Checkout & Monetary Integrity**:
   - All prices, budgets, totals, and member splits use integer paise (`100 paise = ₹1`).
   - Stale snapshot prices and inactive assigned members block checkout until resolved.
   - Atomic `UPDATE carts SET status='CHECKED_OUT' WHERE id=? AND status='ACTIVE'` prevents duplicate orders from repeated/concurrent checkout requests.
5. **Simulated Collective Rewards**:
   - Persisted in `group_preferences` with original `achieved_at` and `order_id`; never duplicated and never redeemed for real currency.
6. **LLM Safety**:
   - The LLM never receives database access or generates new menu items; it only explains pre-ranked seeded candidate IDs and is strictly validated before returning.
