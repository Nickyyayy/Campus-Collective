"""Stage 2 Group Food Memory builder and query routes.

Product rules enforced here:
- Only PERMANENT groups maintain persistent Group Food Memory.
- TEMPORARY groups never create or retain persistent memory.
- Only COMPLETED orders contribute to Group Food Memory; CANCELLED/PENDING orders are ignored.
- Orders remain the canonical source of truth; memory is deterministically rebuildable.
"""

import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from backend.auth import get_current_user
from backend.database import get_db
from backend.groups import get_group_or_404, require_group_member
from backend.models import Cart, CartItem, Group, GroupFoodMemory, MenuItem, Order, User
from backend.schemas import (
    CuisineSummaryOut,
    DishSummaryOut,
    FoodMemoryOut,
    MealTimeSummaryOut,
    RecentChoiceOut,
    RestaurantSummaryOut,
    SpendingPatternOut,
)

router = APIRouter(prefix="/api/v1/groups", tags=["food-memory"])


def classify_meal_time(dt: Optional[datetime]) -> str:
    """Bucket a timestamp into a campus meal occasion using local time."""
    if dt is None:
        local_dt = datetime.now().astimezone()
    else:
        aware = dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
        local_dt = aware.astimezone()

    hour = local_dt.hour
    minute = local_dt.minute
    total_mins = hour * 60 + minute

    if 6 * 60 <= total_mins < 11 * 60:
        return "BREAKFAST"
    if 11 * 60 <= total_mins < 15 * 60 + 30:
        return "LUNCH"
    if 15 * 60 + 30 <= total_mins < 18 * 60 + 30:
        return "SNACKS"
    if 18 * 60 + 30 <= total_mins < 22 * 60 + 30:
        return "DINNER"
    return "LATE_NIGHT"


def _compute_spending_trend(totals: list[int]) -> str:
    """Compare the latest order total against prior completed orders."""
    if len(totals) < 2:
        return "INSUFFICIENT_DATA"
    prior_avg = sum(totals[:-1]) / len(totals[:-1])
    if prior_avg <= 0:
        return "STEADY"
    delta_ratio = (totals[-1] - prior_avg) / prior_avg
    if delta_ratio >= 0.10:
        return "INCREASING"
    if delta_ratio <= -0.10:
        return "DECREASING"
    return "STEADY"


def _build_repetition_indicators(
    dishes: list[dict[str, Any]],
    restaurants: list[dict[str, Any]],
    recent_choices: list[dict[str, Any]],
    completed_count: int,
) -> list[str]:
    indicators: list[str] = []
    for r in restaurants:
        if r["is_repeated"]:
            indicators.append(
                f"{r['restaurant_name']} ordered in {r['order_count']} of {completed_count} completed orders."
            )
    for d in dishes:
        if d["is_repeated"]:
            indicators.append(
                f"{d['name']} is a repeat favorite ({d['order_count']} orders, {d['total_quantity']}x total)."
            )
    if len(recent_choices) >= 2:
        latest_dishes = set(recent_choices[0].get("dishes", []))
        prev_dishes = set(recent_choices[1].get("dishes", []))
        back_to_back = sorted(latest_dishes & prev_dishes)
        if back_to_back:
            indicators.append(
                f"Back-to-back repeat in last 2 orders: {', '.join(back_to_back[:3])}."
            )
    return indicators


def rebuild_group_food_memory(db: Session, group_id: int) -> Optional[GroupFoodMemory]:
    """Deterministically rebuild GroupFoodMemory from completed orders for a permanent group.

    Safe to run repeatedly. Never creates memory for TEMPORARY groups.
    Does not commit so callers (e.g., checkout transactions) control commit boundaries.
    """
    group = db.scalars(select(Group).where(Group.id == group_id)).first()
    if group is None:
        return None

    if group.group_type != "PERMANENT":
        db.execute(delete(GroupFoodMemory).where(GroupFoodMemory.group_id == group_id))
        db.flush()
        return None

    completed_orders = list(
        db.scalars(
            select(Order)
            .options(
                joinedload(Order.cart)
                .joinedload(Cart.items)
                .joinedload(CartItem.menu_item)
                .joinedload(MenuItem.restaurant)
            )
            .where(Order.group_id == group_id, Order.status == "COMPLETED")
            .order_by(Order.completed_at.asc(), Order.id.asc())
        )
        .unique()
        .all()
    )

    memory = db.scalars(
        select(GroupFoodMemory).where(GroupFoodMemory.group_id == group_id)
    ).first()

    if not completed_orders:
        if memory is not None:
            db.delete(memory)
            db.flush()
        return None

    cuisine_orders: dict[str, set[int]] = defaultdict(set)
    cuisine_items: dict[str, int] = defaultdict(int)
    dish_stats: dict[int, dict[str, Any]] = {}
    restaurant_orders: dict[int, set[int]] = defaultdict(set)
    restaurant_items: dict[int, int] = defaultdict(int)
    restaurant_meta: dict[int, tuple[str, str]] = {}
    meal_time_counts: dict[str, int] = defaultdict(int)
    order_totals: list[int] = []
    recent_choices: list[dict[str, Any]] = []
    total_qty_all = 0

    for order in completed_orders:
        order_totals.append(int(order.total_paise))
        meal_time = classify_meal_time(order.completed_at or order.created_at)
        meal_time_counts[meal_time] += 1

        order_restaurants: list[str] = []
        order_dishes: list[str] = []

        cart_items = order.cart.items if order.cart else []
        for ci in cart_items:
            mi = ci.menu_item
            rest = mi.restaurant
            qty = int(ci.quantity)
            total_qty_all += qty

            cuisine_orders[rest.cuisine].add(order.id)
            cuisine_items[rest.cuisine] += qty

            restaurant_orders[rest.id].add(order.id)
            restaurant_items[rest.id] += qty
            restaurant_meta[rest.id] = (rest.name, rest.cuisine)
            if rest.name not in order_restaurants:
                order_restaurants.append(rest.name)

            order_dishes.append(mi.name)
            ts = (order.completed_at or order.created_at).isoformat() if (order.completed_at or order.created_at) else None
            if mi.id not in dish_stats:
                dish_stats[mi.id] = {
                    "menu_item_id": mi.id,
                    "name": mi.name,
                    "restaurant_name": rest.name,
                    "cuisine": rest.cuisine,
                    "order_ids": {order.id},
                    "total_quantity": qty,
                    "last_ordered_at": ts,
                }
            else:
                dish_stats[mi.id]["order_ids"].add(order.id)
                dish_stats[mi.id]["total_quantity"] += qty
                dish_stats[mi.id]["last_ordered_at"] = ts

        recent_choices.append(
            {
                "order_id": order.id,
                "completed_at": (order.completed_at or order.created_at).isoformat()
                if (order.completed_at or order.created_at)
                else None,
                "total_paise": int(order.total_paise),
                "meal_time": meal_time,
                "restaurants": order_restaurants,
                "dishes": order_dishes,
            }
        )

    recent_choices_desc = list(reversed(recent_choices))[:5]
    completed_count = len(completed_orders)

    cuisine_summary = [
        {
            "cuisine": cuisine,
            "order_count": len(order_ids),
            "item_count": cuisine_items[cuisine],
            "share_percent": round((cuisine_items[cuisine] / total_qty_all) * 100, 1)
            if total_qty_all > 0
            else 0.0,
        }
        for cuisine, order_ids in cuisine_orders.items()
    ]
    cuisine_summary.sort(key=lambda x: (-x["item_count"], -x["order_count"], x["cuisine"]))

    dish_summary = [
        {
            "menu_item_id": d["menu_item_id"],
            "name": d["name"],
            "restaurant_name": d["restaurant_name"],
            "cuisine": d["cuisine"],
            "order_count": len(d["order_ids"]),
            "total_quantity": d["total_quantity"],
            "last_ordered_at": d["last_ordered_at"],
            "is_repeated": len(d["order_ids"]) >= 2,
        }
        for d in dish_stats.values()
    ]
    dish_summary.sort(key=lambda x: (-x["order_count"], -x["total_quantity"], x["name"]))

    restaurant_summary = [
        {
            "restaurant_id": rid,
            "restaurant_name": restaurant_meta[rid][0],
            "cuisine": restaurant_meta[rid][1],
            "order_count": len(order_ids),
            "item_count": restaurant_items[rid],
            "is_repeated": len(order_ids) >= 2,
        }
        for rid, order_ids in restaurant_orders.items()
    ]
    restaurant_summary.sort(key=lambda x: (-x["order_count"], -x["item_count"], x["restaurant_name"]))

    total_spent = sum(order_totals)
    spending_summary = {
        "total_spent_paise": total_spent,
        "average_order_paise": total_spent // completed_count,
        "min_order_paise": min(order_totals),
        "max_order_paise": max(order_totals),
        "last_order_paise": order_totals[-1],
        "trend": _compute_spending_trend(order_totals),
    }

    meal_time_summary = [
        {
            "meal_time": mt,
            "order_count": cnt,
            "share_percent": round((cnt / completed_count) * 100, 1),
        }
        for mt, cnt in meal_time_counts.items()
    ]
    meal_time_summary.sort(key=lambda x: (-x["order_count"], x["meal_time"]))

    if memory is None:
        memory = GroupFoodMemory(group_id=group_id)
        db.add(memory)

    memory.completed_order_count = completed_count
    memory.cuisine_summary_json = json.dumps(cuisine_summary)
    memory.dish_summary_json = json.dumps(dish_summary)
    memory.restaurant_summary_json = json.dumps(restaurant_summary)
    memory.spending_summary_json = json.dumps(spending_summary)
    memory.meal_time_summary_json = json.dumps(meal_time_summary)
    memory.recent_choices_json = json.dumps(recent_choices_desc)
    memory.updated_at = datetime.now(timezone.utc)
    db.flush()
    return memory


def load_or_sync_group_food_memory(db: Session, group: Group) -> Optional[GroupFoodMemory]:
    """Return synced GroupFoodMemory for a permanent group, rebuilding if missing or stale."""
    if group.group_type != "PERMANENT":
        return None

    actual_completed_count = int(
        db.scalar(
            select(func.count(Order.id)).where(
                Order.group_id == group.id,
                Order.status == "COMPLETED",
            )
        )
        or 0
    )
    existing = db.scalars(
        select(GroupFoodMemory).where(GroupFoodMemory.group_id == group.id)
    ).first()

    if actual_completed_count == 0:
        if existing is not None:
            db.delete(existing)
            db.commit()
        return None

    if existing is None or existing.completed_order_count != actual_completed_count:
        rebuilt = rebuild_group_food_memory(db, group.id)
        db.commit()
        return rebuilt
    return existing


def _safe_json_load(raw: str, default: Any) -> Any:
    try:
        return json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return default


def memory_to_out(group: Group, memory: Optional[GroupFoodMemory], completed_count: int) -> FoodMemoryOut:
    """Convert GroupFoodMemory ORM row into FoodMemoryOut response schema."""
    if group.group_type == "TEMPORARY":
        return FoodMemoryOut(
            group_id=group.id,
            group_type="TEMPORARY",
            status="NOT_APPLICABLE_TEMPORARY",
            completed_order_count=completed_count,
            memory_available=False,
            message=(
                "Temporary groups do not build or retain persistent Group Food Memory. "
                "Recommendations for temporary groups use currently active members' preferences only."
            ),
        )

    if memory is None or completed_count == 0:
        return FoodMemoryOut(
            group_id=group.id,
            group_type="PERMANENT",
            status="EMPTY",
            completed_order_count=0,
            memory_available=False,
            message=(
                "No completed orders yet. Complete this permanent group's manual first order "
                "to seed its Group Food Memory and unlock group recommendations."
            ),
        )

    cuisines_raw = _safe_json_load(memory.cuisine_summary_json, [])
    dishes_raw = _safe_json_load(memory.dish_summary_json, [])
    restaurants_raw = _safe_json_load(memory.restaurant_summary_json, [])
    spending_raw = _safe_json_load(memory.spending_summary_json, {})
    meal_times_raw = _safe_json_load(memory.meal_time_summary_json, [])
    recent_raw = _safe_json_load(memory.recent_choices_json, [])

    if isinstance(cuisines_raw, dict):
        cuisines_raw = []
    if isinstance(restaurants_raw, dict):
        restaurants_raw = []
    if isinstance(meal_times_raw, dict):
        meal_times_raw = []

    indicators = _build_repetition_indicators(
        dishes_raw, restaurants_raw, recent_raw, memory.completed_order_count
    )

    return FoodMemoryOut(
        group_id=group.id,
        group_type="PERMANENT",
        status="READY",
        completed_order_count=memory.completed_order_count,
        memory_available=True,
        message=(
            f"Group Food Memory built from {memory.completed_order_count} completed order(s). "
            "Cancelled or incomplete orders are excluded."
        ),
        favorite_cuisines=[CuisineSummaryOut(**c) for c in cuisines_raw],
        frequent_dishes=[DishSummaryOut(**d) for d in dishes_raw],
        repeated_restaurants=[RestaurantSummaryOut(**r) for r in restaurants_raw],
        spending_patterns=SpendingPatternOut(**spending_raw)
        if spending_raw
        else SpendingPatternOut(),
        common_meal_times=[MealTimeSummaryOut(**m) for m in meal_times_raw],
        recent_choices=[RecentChoiceOut(**rc) for rc in recent_raw],
        repetition_indicators=indicators,
        updated_at=memory.updated_at,
    )


@router.get("/{group_id}/food-memory", response_model=FoodMemoryOut)
def get_food_memory(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FoodMemoryOut:
    """Return structured Group Food Memory summary (permanent groups only)."""
    group = get_group_or_404(db, group_id)
    require_group_member(db, group_id, current_user.id, active_only=False)

    completed_count = int(
        db.scalar(
            select(func.count(Order.id)).where(
                Order.group_id == group_id,
                Order.status == "COMPLETED",
            )
        )
        or 0
    )

    if group.group_type == "TEMPORARY":
        return memory_to_out(group, None, completed_count)

    memory = load_or_sync_group_food_memory(db, group)
    return memory_to_out(group, memory, completed_count)
