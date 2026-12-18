"""Stage 3 simulated, persistent collective group rewards & milestones.

Product rules enforced here:
- Strictly driven by COMPLETED orders (CANCELLED / PENDING / incomplete orders are ignored).
- Persists achieved milestones in `group_preferences` (key: `collective_rewards_v1`) so awards
  survive server restarts and are never duplicated.
- Does NOT touch `group_food_memory`, so temporary-group memory rules stay intact.
- Clearly flagged as simulated prototype rewards with no real monetary value or redemption.
"""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.models import Budget, GroupPreference, Order
from backend.schemas import RewardMilestoneOut, RewardsResponse

REWARDS_PREF_KEY = "collective_rewards_v1"
REWARDS_DISCLAIMER = (
    "Simulated prototype rewards only — milestones have no real monetary value, "
    "coupons, or Swiggy redemption."
)


@dataclass(frozen=True)
class MilestoneDef:
    id: str
    title: str
    description: str
    badge_label: str
    target_value: int
    points: int


MILESTONE_DEFS: tuple[MilestoneDef, ...] = (
    MilestoneDef(
        id="FIRST_COLLECTIVE_ORDER",
        title="First Collective Order",
        description="Complete your group's first simulated shared order.",
        badge_label="Starter Squad",
        target_value=1,
        points=50,
    ),
    MilestoneDef(
        id="THREE_COMPLETED_ORDERS",
        title="3 Completed Orders",
        description="Build momentum with 3 completed group orders.",
        badge_label="Regular Crew",
        target_value=3,
        points=100,
    ),
    MilestoneDef(
        id="FIVE_COMPLETED_ORDERS",
        title="5 Completed Orders",
        description="Reach campus-squad legend status with 5 completed group orders.",
        badge_label="Campus Legends",
        target_value=5,
        points=200,
    ),
    MilestoneDef(
        id="WITHIN_GROUP_BUDGET",
        title="Staying Within Group Budget",
        description="Complete an order while staying within a configured group budget.",
        badge_label="Smart Spenders",
        target_value=1,
        points=75,
    ),
    MilestoneDef(
        id="MULTI_MEMBER_SQUAD",
        title="Shared Table",
        description="Complete a group order with 2 or more participating members.",
        badge_label="Squad Sync",
        target_value=1,
        points=75,
    ),
)

TOTAL_MILESTONES = len(MILESTONE_DEFS)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_load_dict(raw: Optional[str]) -> dict[str, dict[str, Any]]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return {
                str(k): v for k, v in parsed.items() if isinstance(v, dict)
            }
    except (TypeError, json.JSONDecodeError):
        pass
    return {}


def _order_timestamp(order: Order) -> datetime:
    ts = order.completed_at or order.created_at
    if ts is None:
        return datetime.now(timezone.utc)
    return ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)


def _find_first_within_budget_order(
    completed_orders: list[Order],
    budget: Optional[Budget],
) -> Optional[int]:
    """Return the order ID of the first completed order that stayed within the group budget."""
    if budget is None or budget.amount_paise <= 0 or not completed_orders:
        return None

    limit = int(budget.amount_paise)
    if budget.period == "ORDER":
        for order in completed_orders:
            if int(order.total_paise) <= limit:
                return order.id
        return None

    window_days = 7 if budget.period == "WEEKLY" else 30
    for idx, order in enumerate(completed_orders):
        order_ts = _order_timestamp(order)
        cutoff = order_ts - timedelta(days=window_days)
        window_total = 0
        for earlier in completed_orders[: idx + 1]:
            if _order_timestamp(earlier) >= cutoff:
                window_total += int(earlier.total_paise)
        if window_total <= limit:
            return order.id
    return None


def _find_first_multi_member_order(completed_orders: list[Order]) -> Optional[int]:
    for order in completed_orders:
        active_participants = [
            om for om in order.order_members if om.contribution_paise > 0 or om.item_summary_json != "[]"
        ]
        if len(active_participants) >= 2:
            return order.id
    return None


def count_achieved_rewards(db: Session, group_id: int) -> int:
    """Fast lookup of persisted achieved reward count for group summary lists."""
    pref = db.scalars(
        select(GroupPreference).where(
            GroupPreference.group_id == group_id,
            GroupPreference.preference_key == REWARDS_PREF_KEY,
        )
    ).first()
    if pref is None:
        return 0
    data = _safe_load_dict(pref.preference_value)
    valid_ids = {m.id for m in MILESTONE_DEFS}
    return sum(1 for k in data if k in valid_ids)


def sync_group_rewards(
    db: Session,
    group_id: int,
    commit: bool = False,
) -> RewardsResponse:
    """Evaluate and persist simulated collective milestones from COMPLETED orders only."""
    completed_orders = list(
        db.scalars(
            select(Order)
            .options(joinedload(Order.order_members))
            .where(Order.group_id == group_id, Order.status == "COMPLETED")
            .order_by(Order.completed_at.asc(), Order.id.asc())
        )
        .unique()
        .all()
    )
    completed_count = len(completed_orders)
    valid_order_ids = {o.id for o in completed_orders}

    budget = db.scalars(
        select(Budget).where(Budget.scope_type == "GROUP", Budget.scope_id == group_id)
    ).first()

    pref = db.scalars(
        select(GroupPreference).where(
            GroupPreference.group_id == group_id,
            GroupPreference.preference_key == REWARDS_PREF_KEY,
        )
    ).first()
    existing_awards = _safe_load_dict(pref.preference_value if pref else None)

    # Keep only persisted awards whose order_id is still a valid COMPLETED order
    # (prevents stale awards if orders were reverted/cancelled outside checkout flow).
    # Note: WITHIN_GROUP_BUDGET stays earned once achieved against a valid completed order
    # even if a later order pushes spend over budget.
    updated_awards: dict[str, dict[str, Any]] = {}
    dirty = False
    for m_id, meta in existing_awards.items():
        oid = meta.get("order_id")
        if isinstance(oid, int) and oid in valid_order_ids:
            updated_awards[m_id] = meta
        else:
            dirty = True

    within_budget_order_id = _find_first_within_budget_order(completed_orders, budget)
    multi_member_order_id = _find_first_multi_member_order(completed_orders)

    now_iso = _utc_now_iso()
    milestones_out: list[RewardMilestoneOut] = []
    total_points = 0
    achieved_count = 0

    for mdef in MILESTONE_DEFS:
        current_value = 0
        trigger_order_id: Optional[int] = None

        if mdef.id == "FIRST_COLLECTIVE_ORDER":
            current_value = min(completed_count, mdef.target_value)
            if completed_count >= 1:
                trigger_order_id = completed_orders[0].id
        elif mdef.id == "THREE_COMPLETED_ORDERS":
            current_value = min(completed_count, mdef.target_value)
            if completed_count >= 3:
                trigger_order_id = completed_orders[2].id
        elif mdef.id == "FIVE_COMPLETED_ORDERS":
            current_value = min(completed_count, mdef.target_value)
            if completed_count >= 5:
                trigger_order_id = completed_orders[4].id
        elif mdef.id == "WITHIN_GROUP_BUDGET":
            if mdef.id in updated_awards:
                current_value = 1
                trigger_order_id = updated_awards[mdef.id].get("order_id")
            elif within_budget_order_id is not None:
                current_value = 1
                trigger_order_id = within_budget_order_id
        elif mdef.id == "MULTI_MEMBER_SQUAD":
            if mdef.id in updated_awards:
                current_value = 1
                trigger_order_id = updated_awards[mdef.id].get("order_id")
            elif multi_member_order_id is not None:
                current_value = 1
                trigger_order_id = multi_member_order_id

        achieved = current_value >= mdef.target_value
        achieved_at_dt: Optional[datetime] = None
        awarded_order_id: Optional[int] = None

        if achieved:
            if mdef.id not in updated_awards:
                updated_awards[mdef.id] = {
                    "achieved_at": now_iso,
                    "order_id": trigger_order_id,
                }
                dirty = True
            meta = updated_awards[mdef.id]
            raw_ts = meta.get("achieved_at")
            if isinstance(raw_ts, str):
                try:
                    achieved_at_dt = datetime.fromisoformat(raw_ts)
                except ValueError:
                    achieved_at_dt = None
            raw_oid = meta.get("order_id")
            awarded_order_id = raw_oid if isinstance(raw_oid, int) else None
            m_status = "ACHIEVED"
            achieved_count += 1
            total_points += mdef.points
        elif current_value > 0:
            m_status = "IN_PROGRESS"
        else:
            m_status = "LOCKED"

        progress_pct = round((current_value / mdef.target_value) * 100.0, 1) if mdef.target_value > 0 else 0.0
        milestones_out.append(
            RewardMilestoneOut(
                id=mdef.id,
                title=mdef.title,
                description=mdef.description,
                badge_label=mdef.badge_label,
                status=m_status,  # type: ignore[arg-type]
                current_value=current_value,
                target_value=mdef.target_value,
                progress_percent=progress_pct,
                points=mdef.points,
                achieved_at=achieved_at_dt,
                order_id=awarded_order_id,
            )
        )

    if dirty or (pref is None and updated_awards):
        serialized = json.dumps(updated_awards, sort_keys=True)
        if pref is None:
            pref = GroupPreference(
                group_id=group_id,
                preference_key=REWARDS_PREF_KEY,
                preference_value=serialized,
            )
            db.add(pref)
        else:
            pref.preference_value = serialized
            pref.updated_at = datetime.now(timezone.utc)
        db.flush()
        if commit:
            db.commit()

    message = (
        f"{achieved_count} of {TOTAL_MILESTONES} simulated collective milestones unlocked "
        f"({total_points} pts) from {completed_count} completed order(s)."
        if achieved_count > 0
        else "Complete your first simulated group order to unlock collective milestones."
    )

    return RewardsResponse(
        group_id=group_id,
        status="READY",
        is_simulated=True,
        completed_order_count=completed_count,
        achieved_count=achieved_count,
        total_milestones=TOTAL_MILESTONES,
        total_points=total_points,
        disclaimer=REWARDS_DISCLAIMER,
        milestones=milestones_out,
        message=message,
    )
