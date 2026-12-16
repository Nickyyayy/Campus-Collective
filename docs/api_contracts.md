# Swiggy Campus Collective — API Contracts (`/api/v1`)

All endpoints below are local prototype endpoints served by FastAPI on `http://localhost:8000`.
Authentication uses a simple demo header `X-Demo-User-Id: <user_id>` (or query/token returned by `demo-login`) suitable only for local prototype testing.

## Health
- `GET /health` -> `{"status": "ok", "app": "Swiggy Campus Collective", "stage": 1}`

## Auth & User Profiles
- `POST /api/v1/auth/demo-login`
  - Request: `{"username": "aarav"}` (or `{"user_id": 1}`)
  - Response: `DemoLoginResponse` (`access_token`, `token_type`, `user`, `is_demo: true`)
- `GET /api/v1/users/demo-accounts`
  - Lists available seeded demo student accounts for quick selection on the login screen.
- `GET /api/v1/users/me`
  - Returns current user, `student_profile`, and `food_preferences`.
- `PUT /api/v1/users/preferences`
  - Request: `{"cuisine_preferences": [...], "dietary_tags": [...], "allergy_tags": [...], "dislikes": [...]}`
  - Response: Updated `UserDetailResponse`.

## Groups
- `GET /api/v1/groups` — List groups the current user belongs to (active or historical).
- `POST /api/v1/groups` — Create a `TEMPORARY` or `PERMANENT` group (`name`, `group_type`, optional `budget_paise`).
- `POST /api/v1/groups/join` — Join an active group using `join_code`. Rejects closed/expired groups; prevents duplicate active membership.
- `GET /api/v1/groups/{group_id}` — Group details, active members (with their food preferences/restrictions), and pickup points.
- `POST /api/v1/groups/{group_id}/close` — Close a `TEMPORARY` group (or mark expired).

## Restaurants, Menus & Pickup Points
- `GET /api/v1/restaurants` — List seeded demo restaurants (`is_demo_data: true`).
- `GET /api/v1/restaurants/{restaurant_id}/menu` — List menu items for a restaurant.
- `GET /api/v1/pickup-points` — List active campus pickup points.

## Shared Cart & Splits
- `GET /api/v1/groups/{group_id}/cart` — Active shared cart, line items (`added_by_user`, `assigned_member`), subtotal, and member split summary.
- `POST /api/v1/groups/{group_id}/cart/items` — Add item (`menu_item_id`, `quantity`, optional `assigned_member_id`, optional `notes`).
- `PATCH /api/v1/groups/{group_id}/cart/items/{item_id}` — Update `quantity`, `assigned_member_id`, or `notes`.
- `DELETE /api/v1/groups/{group_id}/cart/items/{item_id}` — Remove item from active cart.
- `GET /api/v1/groups/{group_id}/cart/split` — Item-based member contributions (primary) and equal-split reference (secondary).

## Budget
- `GET /api/v1/groups/{group_id}/budget` — Group budget limit, completed-order spending, current cart total, remaining budget, and basic affordability warnings.
- `PUT /api/v1/groups/{group_id}/budget` — Set/update group budget (`amount_paise`, `period`).

## Orders & History
- `POST /api/v1/groups/{group_id}/orders/preview` — Validate active cart, group membership, item availability, pickup point, budget, and active member dietary restrictions/allergies.
- `POST /api/v1/groups/{group_id}/orders` — Simulated checkout (`pickup_point_id`, `confirm_simulated_checkout: true`). Creates completed order, `order_members`, `spending_records`, and clears/completes the cart.
- `GET /api/v1/groups/{group_id}/history` — Completed order history for the group.
- `GET /api/v1/orders/recent` — Recent completed orders across the current user's groups.

## Stage 2 Compatibility Contracts (Stubbed in Stage 1)
- `GET /api/v1/groups/{group_id}/food-memory`
  - Stage 1 returns `status: "NOT_IMPLEMENTED"`, `completed_order_count`, and message explaining Stage 2 Group Food Memory.
- `POST /api/v1/groups/{group_id}/recommendations`
  - Enforces eligibility rule (`NOT_ENOUGH_HISTORY` for permanent groups with 0 completed orders) and returns structured `NOT_IMPLEMENTED` / empty recommendations contract for Stage 1.
- `GET /api/v1/groups/{group_id}/rewards`
  - Returns Stage 1 simulated collective milestone placeholder (`completed_order_count`, `status: "NOT_IMPLEMENTED"`).
