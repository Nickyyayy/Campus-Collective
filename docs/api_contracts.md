# Swiggy Campus Collective — API Contracts (`/api/v1`)

All endpoints below are local prototype endpoints served by FastAPI on `http://localhost:8000`.
Authentication uses the local demo header `X-Demo-User-Id: <user_id>` (or `Authorization: Bearer demo-user-<id>`).

## Health
- `GET /health` -> `{"status": "ok", "app": "Swiggy Campus Collective", "stage": 3}`

## Auth & User Profiles
- `POST /api/v1/auth/demo-login` — Sign in with `{"username": "aarav"}` or `{"user_id": 1}`.
- `GET /api/v1/users/demo-accounts` — List seeded demo accounts.
- `GET /api/v1/users/me` — Current demo user, `student_profile`, and `food_preferences`.
- `PUT /api/v1/users/preferences` — Update `cuisine_preferences`, `dietary_tags`, `allergy_tags`, `dislikes`.

## Groups
- `GET /api/v1/groups` — List groups for current user (includes `achieved_reward_count` and `total_rewards_count`).
- `POST /api/v1/groups` — Create `TEMPORARY` or `PERMANENT` group (`name`, `group_type`, optional `budget_paise`, `budget_period`).
- `POST /api/v1/groups/join` — Join active group via `join_code` (`400` if closed/expired, `409` if duplicate active member).
- `GET /api/v1/groups/{group_id}` — Group details, active members with preferences, and `recommendation_eligible`.
- `POST /api/v1/groups/{group_id}/close` — Close an active `TEMPORARY` group (`400` for `PERMANENT` or already `EXPIRED`).

## Restaurants, Menus & Pickup Points
- `GET /api/v1/restaurants` — List seeded demo restaurants (`is_demo_data: true`).
- `GET /api/v1/restaurants/{restaurant_id}/menu` — List seeded menu items.
- `GET /api/v1/pickup-points` — List active campus pickup points.

## Shared Cart & Splits
- `GET /api/v1/groups/{group_id}/cart` — Active shared cart, line items (including `current_menu_price_paise`, `price_changed`, `assigned_member_is_active`), and member split totals.
- `POST /api/v1/groups/{group_id}/cart/items` — Add item (`menu_item_id`, `quantity` 1..50, optional `assigned_member_id`, `notes`).
- `PATCH /api/v1/groups/{group_id}/cart/items/{item_id}` — Update `quantity`, `assigned_member_id`, `clear_assigned_member`, `notes`.
- `DELETE /api/v1/groups/{group_id}/cart/items/{item_id}` — Remove item.
- `POST /api/v1/groups/{group_id}/cart/sync-prices` — Refresh stale snapshot prices in the active cart to match current `MenuItem.price_paise`.
- `GET /api/v1/groups/{group_id}/cart/split` — Integer-paise item-based primary split and equal-split reference.

## Budget Intelligence
- `GET /api/v1/groups/{group_id}/budget` — `has_budget`, `amount_paise`, `period`, `completed_spent_paise`, `period_spent_paise`, `active_cart_paise`, `remaining_after_completed_paise`, `remaining_with_cart_paise`, `completed_order_count`, `average_order_paise`, `last_order_paise`, `spending_trend`, `trend_note`, `utilization_percent`, `per_member_projected_paise`, `affordability_status` (`OK` | `NEAR_LIMIT` | `OVER_BUDGET` | `UNSET`), `cart_exceeds_budget`, `warnings`.
- `PUT /api/v1/groups/{group_id}/budget` — Set/update group budget (`amount_paise`, `period`: `ORDER` | `WEEKLY` | `MONTHLY`). Rejects `CLOSED`/`EXPIRED` groups with `400`.

## Orders & History
- `POST /api/v1/groups/{group_id}/orders/preview` — Validates group status, cart non-emptiness, item availability, price drift (`price_change_warnings`), inactive assigned members, pickup point, budget warnings, and dietary/allergy conflicts (generic `CONTAINS_<ALLERGY>`, `VEG`, `VEGAN`, `GLUTEN_FREE`).
- `POST /api/v1/groups/{group_id}/orders` — Atomic simulated checkout (`pickup_point_id`, `confirm_simulated_checkout: true`). Rejects already-checked-out carts with `400`. Rebuilds `GroupFoodMemory` for permanent groups and syncs simulated collective rewards.
- `GET /api/v1/groups/{group_id}/history` — Completed order history for the group.
- `GET /api/v1/orders/recent` — Recent completed orders across user's groups.

## Group Food Memory
- `GET /api/v1/groups/{group_id}/food-memory`
  - Temporary groups: `status: "NOT_APPLICABLE_TEMPORARY"`, `memory_available: false`.
  - Permanent group with 0 completed orders: `status: "EMPTY"`, `memory_available: false`.
  - Permanent group with >=1 completed orders: `status: "READY"`, `memory_available: true`, plus `favorite_cuisines`, `frequent_dishes`, `repeated_restaurants`, `spending_patterns`, `common_meal_times`, `recent_choices`, `repetition_indicators`.

## Group Recommendations
- `POST /api/v1/groups/{group_id}/recommendations`
  - Optional body: `{"meal_occasion": "LUNCH", "season": "MONSOON", "context_note": "...", "max_results": 6}`
  - Rejects `CLOSED`/`EXPIRED` groups with `400`.
  - Response: `status` (`READY` | `NOT_ENOUGH_HISTORY` | `NO_VALID_CANDIDATES`), `eligibility_reason`, `memory_used`, `generated_at`, `meal_occasion`, `engine_backend` (`cpp_pybind11` | `python_fallback`), `ai_provider_used`, `recommendations[]`, `reason`.

## Simulated Collective Rewards (Stage 3)
- `GET /api/v1/groups/{group_id}/rewards`
  - Strictly derived from `COMPLETED` orders and persisted in `group_preferences` (`preference_key = "collective_rewards_v1"`). No duplicate awards; survives restarts; no real monetary redemption.
  - Response:
    ```json
    {
      "group_id": 1,
      "status": "READY",
      "is_simulated": true,
      "completed_order_count": 3,
      "achieved_count": 4,
      "total_milestones": 5,
      "total_points": 300,
      "disclaimer": "Simulated prototype rewards only — milestones have no real monetary value, coupons, or Swiggy redemption.",
      "message": "4 of 5 simulated collective milestones unlocked (300 pts) from 3 completed order(s).",
      "milestones": [
        {
          "id": "FIRST_COLLECTIVE_ORDER",
          "title": "First Collective Order",
          "description": "Complete your group's first simulated shared order.",
          "badge_label": "Starter Squad",
          "status": "ACHIEVED",
          "current_value": 1,
          "target_value": 1,
          "progress_percent": 100.0,
          "points": 50,
          "achieved_at": "2026-12-18T16:00:00+00:00",
          "order_id": 1
        }
      ]
    }
    ```
