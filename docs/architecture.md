# Swiggy Campus Collective — Architecture (Stage 1)

> **Prototype Notice:** Swiggy Campus Collective is a local, seven-day student prototype. It uses seeded restaurant/menu data, simulated checkout, local SQLite persistence, and demo login accounts. It is not connected to live Swiggy services or payment gateways.

## 1. System Overview

- **Frontend (`frontend/`)**: React + TypeScript + Vite single-page application running on `http://localhost:5173`.
- **Backend (`backend/`)**: Python + FastAPI + SQLAlchemy + Pydantic REST API running on `http://localhost:8000` (Swagger docs at `/docs`).
- **Database (`data/campus.db`)**: Local SQLite database with `PRAGMA foreign_keys=ON` and integer paise for all monetary values.
- **Future C++17 Engine (`cpp_engine/`)**: Placeholder structure for Stage 2 pybind11 extension (budget feasibility, preference matching, candidate ranking, and splitting). In Stage 1, Python handles all calculations cleanly behind stable service interfaces.

## 2. Backend Module Responsibilities

- `database.py`: SQLAlchemy engine, SQLite foreign-key pragma enforcement, session dependency, and schema initialization.
- `models.py`: Complete Stage 1 + Stage 2 SQLAlchemy ORM schema across 16 tables.
- `schemas.py`: Pydantic v2 request/response schemas shared across routes.
- `auth.py`: Local demo authentication (`POST /api/v1/auth/demo-login`, `GET /api/v1/users/me`, `PUT /api/v1/users/preferences`).
- `groups.py`: Group lifecycle (`TEMPORARY` and `PERMANENT`), unique join codes, membership preservation, and close rules.
- `cart.py`: Shared group cart, item attribution (`added_by_user_id`, `assigned_member_id`), and backend item-based + equal-split calculations.
- `orders.py`: Seeded restaurants/menus/pickup points, order preview with dietary & availability & budget checks, simulated checkout, and completed order history.
- `budget.py`: Group budget settings, completed-order spending totals, remaining budget, and basic affordability warnings.
- `food_memory.py`: Stage 1 placeholder and Stage 2 rebuildable Group Food Memory contract.
- `recommendations.py`: Stage 1 contract stub enforcing permanent-group first-order eligibility rules.
- `ai_service.py`: Stage 2 LLM explanation adapter stub with safe fallback interface.
- `seed.py`: Idempotent demo data seeder (demo users, restaurants, menu items, campus pickup points).
- `main.py`: FastAPI entrypoint, CORS configuration, `/health`, and `/api/v1` router registration.

## 3. Core Product Rules

1. **Group Types**:
   - `TEMPORARY`: Single-meal group. Closed after order lifecycle. Does not create persistent Group Food Memory.
   - `PERMANENT`: Recurring group. Retains completed order history. First order is manually selected (no AI recommendations). Stage 2 Group Food Memory is seeded after the first completed order; recommendations become eligible from the second order onward.
2. **Monetary Integrity**: All prices, budgets, and contributions are stored and computed in integer paise (`100 paise = ₹1`).
3. **Source of Truth**: Completed `orders` and `order_members` rows are the canonical source of truth for spending and future Group Food Memory.
4. **Safety**: Active members' current dietary restrictions and allergies are checked at order preview and will serve as hard exclusions in Stage 2 recommendations.
