# Swiggy Campus Collective — API Contracts (`/api/v1`)

All endpoints below are local prototype endpoints served by FastAPI on `http://localhost:8000`.
Authentication uses the local demo header `X-Demo-User-Id: <user_id>` (or `Authorization: Bearer demo-user-<id>`).

## Health
- `GET /health` -> `{"status": "ok", "app": "Swiggy Campus Collective", "stage": 2}`

## Auth & User Profiles
- `POST /api/v1/auth/demo-login` — Sign in with `{"username": "aarav"}` or `{"user_id": 1}`.
- `GET /api/v1/users/demo-accounts` — List seeded demo accounts.
- `GET /api/v1/users/me` — Current demo user, `student_profile`, and `food_preferences`.
- `PUT /api/v1/users/preferences` — Update `cuisine_preferences`, `dietary_tags`, `allergy_tags`, `dislikes`.

## Groups
- `GET /api/v1/groups` — List groups for current user.
- `POST /api/v1/groups` — Create `TEMPORARY` or `PERMANENT` group (`name`, `group_type`, optional `budget_paise`, `budget_period`).
- `POST /api/v1/groups/join` — Join active group via `join_code` (`400` if closed/expired, `409` if duplicate active member).
- `GET /api/v1/groups/{group_id}` — Group details, active members with preferences, and `recommendation_eligible`.
- `POST /api/v1/groups/{group_id}/close` — Close a `TEMPORARY` group (`400` for `PERMANENT`).

## Restaurants, Menus & Pickup Points
- `GET /api/v1/restaurants` — List seeded demo restaurants (`is_demo_data: true`).
- `GET /api/v1/restaurants/{restaurant_id}/menu` — List seeded menu items.
- `GET /api/v1/pickup-points` — List active campus pickup points.

## Shared Cart & Splits
- `GET /api/v1/groups/{group_id}/cart` — Active shared cart, line items, and member split totals.
- `POST /api/v1/groups/{group_id}/cart/items` — Add item (`menu_item_id`, `quantity`, optional `assigned_member_id`, `notes`).
- `PATCH /api/v1/groups/{group_id}/cart/items/{item_id}` — Update `quantity`, `assigned_member_id`, `clear_assigned_member`, `notes`.
- `DELETE /api/v1/groups/{group_id}/cart/items/{item_id}` — Remove item.
- `GET /api/v1/groups/{group_id}/cart/split` — Integer-paise item-based primary split and equal-split reference.

## Budget Intelligence (Stage 2)
- `GET /api/v1/groups/{group_id}/budget`
  - Returns `has_budget`, `amount_paise`, `period`, `completed_spent_paise`, `period_spent_paise`, `active_cart_paise`, `remaining_after_completed_paise`, `remaining_with_cart_paise`, `completed_order_count`, `average_order_paise`, `last_order_paise`, `spending_trend`, `trend_note`, `utilization_percent`, `per_member_projected_paise`, `affordability_status` (`OK` | `NEAR_LIMIT` | `OVER_BUDGET` | `UNSET`), `cart_exceeds_budget`, `warnings`.
- `PUT /api/v1/groups/{group_id}/budget` — Set/update group budget (`amount_paise`, `period`: `ORDER` | `WEEKLY` | `MONTHLY`).

## Orders & History
- `POST /api/v1/groups/{group_id}/orders/preview` — Validate cart, availability, pickup point, budget, and active member dietary/allergy conflicts.
- `POST /api/v1/groups/{group_id}/orders` — Simulated checkout (`pickup_point_id`, `confirm_simulated_checkout: true`). Rebuilds `GroupFoodMemory` for permanent groups.
- `GET /api/v1/groups/{group_id}/history` — Completed order history for the group.
- `GET /api/v1/orders/recent` — Recent completed orders across user's groups.

## Group Food Memory (Stage 2)
- `GET /api/v1/groups/{group_id}/food-memory`
  - Temporary groups: `status: "NOT_APPLICABLE_TEMPORARY"`, `memory_available: false`.
  - Permanent group with 0 completed orders: `status: "EMPTY"`, `memory_available: false`.
  - Permanent group with >=1 completed orders: `status: "READY"`, `memory_available: true`, plus:
    - `favorite_cuisines`: `[{cuisine, order_count, item_count, share_percent}]`
    - `frequent_dishes`: `[{menu_item_id, name, restaurant_name, cuisine, order_count, total_quantity, last_ordered_at, is_repeated}]`
    - `repeated_restaurants`: `[{restaurant_id, restaurant_name, cuisine, order_count, item_count, is_repeated}]`
    - `spending_patterns`: `{total_spent_paise, average_order_paise, min_order_paise, max_order_paise, last_order_paise, trend}`
    - `common_meal_times`: `[{meal_time, order_count, share_percent}]`
    - `recent_choices`: `[{order_id, completed_at, total_paise, meal_time, restaurants, dishes}]`
    - `repetition_indicators`: `[string]`

## Group Recommendations (Stage 2)
- `POST /api/v1/groups/{group_id}/recommendations`
  - Optional body: `{"meal_occasion": "LUNCH", "season": "MONSOON", "context_note": "...", "max_results": 6}`
  - Response:
    ```json
    {
      "status": "READY | NOT_ENOUGH_HISTORY | NO_VALID_CANDIDATES",
      "eligibility_reason": "...",
      "memory_used": true,
      "generated_at": "2026-12-16T15:40:00Z",
      "meal_occasion": "LUNCH",
      "engine_backend": "cpp_pybind11 | python_fallback",
      "ai_provider_used": "none | openai | gemini",
      "recommendations": [
        {
          "menu_item_id": 6,
          "name": "Classic Masala Dosa",
          "restaurant_name": "Dosa & Co. Express",
          "price_paise": 9500,
          "group_score": 0.872,
          "explanation": "Classic Masala Dosa (Dosa & Co. Express, ₹95): passes all active members' dietary & allergy rules, matches group cuisine preferences.",
          "cuisine": "South Indian",
          "category": "Dosa",
          "dietary_tags": ["VEG", "VEGAN", "GLUTEN_FREE"],
          "budget_suitable": true,
          "repetition_penalized": false
        }
      ],
      "reason": "..."
    }
    ```

## Collective Rewards (Deferred to Stage 3)
- `GET /api/v1/groups/{group_id}/rewards` — Returns `status: "NOT_IMPLEMENTED"`, `completed_order_count`.
