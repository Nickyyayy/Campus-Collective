"""Group budget management and Stage 2 Budget Intelligence calculations."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.cpp_bridge import check_budget_feasibility
from backend.database import get_db
from backend.groups import get_group_or_404, require_group_member
from backend.models import Budget, Cart, CartItem, GroupMember, Order, User
from backend.schemas import BudgetSummaryOut, BudgetUpdateRequest

router = APIRouter(prefix="/api/v1/groups", tags=["budget"])


def _format_inr(paise: int) -> str:
    rupees = paise / 100
    return f"₹{rupees:.0f}" if paise % 100 == 0 else f"₹{rupees:.2f}"


def _active_cart_total_paise(db: Session, group_id: int) -> int:
    cart = db.scalars(
        select(Cart).where(Cart.group_id == group_id, Cart.status == "ACTIVE")
    ).first()
    if cart is None:
        return 0
    total = db.scalar(
        select(func.coalesce(func.sum(CartItem.unit_price_paise * CartItem.quantity), 0)).where(
            CartItem.cart_id == cart.id
        )
    )
    return int(total or 0)


def _compute_trend(completed_orders: list[Order]) -> tuple[str, str]:
    if not completed_orders:
        return "INSUFFICIENT_DATA", "No completed orders yet."
    if len(completed_orders) == 1:
        return (
            "INSUFFICIENT_DATA",
            f"First completed order was {_format_inr(completed_orders[0].total_paise)}; trend unlocks after 2+ orders.",
        )
    totals = [int(o.total_paise) for o in completed_orders]
    prior_avg = sum(totals[:-1]) / len(totals[:-1])
    latest = totals[-1]
    if prior_avg <= 0:
        return "STEADY", "Order spending is steady."
    pct = ((latest - prior_avg) / prior_avg) * 100.0
    if pct >= 10.0:
        return (
            "INCREASING",
            f"Latest order ({_format_inr(latest)}) is {pct:.0f}% above prior average ({_format_inr(int(prior_avg))}).",
        )
    if pct <= -10.0:
        return (
            "DECREASING",
            f"Latest order ({_format_inr(latest)}) is {abs(pct):.0f}% below prior average ({_format_inr(int(prior_avg))}).",
        )
    return (
        "STEADY",
        f"Latest order ({_format_inr(latest)}) is within 10% of prior average ({_format_inr(int(prior_avg))}).",
    )


def compute_budget_summary(
    db: Session,
    group_id: int,
    active_cart_paise: Optional[int] = None,
) -> BudgetSummaryOut:
    """Compute completed spending from orders (source of truth), trend, and budget warnings."""
    budget = db.scalars(
        select(Budget).where(Budget.scope_type == "GROUP", Budget.scope_id == group_id)
    ).first()

    completed_orders = list(
        db.scalars(
            select(Order)
            .where(Order.group_id == group_id, Order.status == "COMPLETED")
            .order_by(Order.completed_at.asc(), Order.id.asc())
        ).all()
    )

    completed_order_count = len(completed_orders)
    completed_spent = sum(int(o.total_paise) for o in completed_orders)
    average_order_paise = (
        completed_spent // completed_order_count if completed_order_count > 0 else 0
    )
    last_order_paise = int(completed_orders[-1].total_paise) if completed_orders else None
    trend, trend_note = _compute_trend(completed_orders)

    active_member_count = int(
        db.scalar(
            select(func.count(GroupMember.id)).where(
                GroupMember.group_id == group_id,
                GroupMember.is_active.is_(True),
            )
        )
        or 0
    )

    cart_paise = (
        active_cart_paise
        if active_cart_paise is not None
        else _active_cart_total_paise(db, group_id)
    )
    per_member_projected = (
        cart_paise // active_member_count if active_member_count > 0 and cart_paise > 0 else None
    )

    if budget is None:
        return BudgetSummaryOut(
            group_id=group_id,
            has_budget=False,
            amount_paise=None,
            period=None,
            completed_spent_paise=completed_spent,
            period_spent_paise=completed_spent,
            active_cart_paise=cart_paise,
            remaining_after_completed_paise=None,
            remaining_with_cart_paise=None,
            completed_order_count=completed_order_count,
            average_order_paise=average_order_paise,
            last_order_paise=last_order_paise,
            spending_trend=trend,  # type: ignore[arg-type]
            trend_note=trend_note,
            utilization_percent=None,
            per_member_projected_paise=per_member_projected,
            affordability_status="UNSET",
            cart_exceeds_budget=False,
            warnings=[],
        )

    now = datetime.now(timezone.utc)
    if budget.period == "ORDER":
        period_spent = 0
    else:
        window_days = 7 if budget.period == "WEEKLY" else 30
        cutoff = now - timedelta(days=window_days)
        period_spent = 0
        for o in completed_orders:
            ts = o.completed_at or o.created_at
            if ts is None:
                period_spent += int(o.total_paise)
            else:
                aware = ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)
                if aware >= cutoff:
                    period_spent += int(o.total_paise)

    feasibility = check_budget_feasibility(
        budget_paise=budget.amount_paise,
        already_spent_paise=period_spent,
        candidate_prices_paise=[cart_paise] if cart_paise > 0 else [],
        active_member_count=max(active_member_count, 1),
    )

    remaining_after_completed = budget.amount_paise - period_spent
    remaining_with_cart = feasibility.remaining_paise
    utilization_percent = (
        round(feasibility.utilization_ratio * 100.0, 1) if budget.amount_paise > 0 else None
    )

    warnings: list[str] = []
    cart_exceeds = False
    if remaining_with_cart < 0:
        over_by = abs(remaining_with_cart)
        if cart_paise > 0:
            cart_exceeds = True
            warnings.append(
                f"Proposed cart ({_format_inr(cart_paise)}) pushes {budget.period.lower()} spend "
                f"over the {_format_inr(budget.amount_paise)} budget by {_format_inr(over_by)}."
            )
        else:
            warnings.append(
                f"Completed spending already exceeds the {_format_inr(budget.amount_paise)} budget "
                f"by {_format_inr(over_by)}."
            )
        affordability = "OVER_BUDGET"
    elif budget.amount_paise > 0 and feasibility.projected_total_paise >= int(budget.amount_paise * 0.85):
        warnings.append(
            f"Approaching {budget.period.lower()} budget limit ({_format_inr(remaining_with_cart)} remaining)."
        )
        affordability = "NEAR_LIMIT"
    else:
        affordability = "OK"

    return BudgetSummaryOut(
        group_id=group_id,
        has_budget=True,
        amount_paise=budget.amount_paise,
        period=budget.period,
        completed_spent_paise=completed_spent,
        period_spent_paise=period_spent,
        active_cart_paise=cart_paise,
        remaining_after_completed_paise=remaining_after_completed,
        remaining_with_cart_paise=remaining_with_cart,
        completed_order_count=completed_order_count,
        average_order_paise=average_order_paise,
        last_order_paise=last_order_paise,
        spending_trend=trend,  # type: ignore[arg-type]
        trend_note=trend_note,
        utilization_percent=utilization_percent,
        per_member_projected_paise=per_member_projected,
        affordability_status=affordability,  # type: ignore[arg-type]
        cart_exceeds_budget=cart_exceeds,
        warnings=warnings,
    )


@router.get("/{group_id}/budget", response_model=BudgetSummaryOut)
def get_group_budget(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BudgetSummaryOut:
    """Retrieve group budget summary, completed spend, trend, and affordability warnings."""
    get_group_or_404(db, group_id)
    require_group_member(db, group_id, current_user.id, active_only=False)
    return compute_budget_summary(db, group_id)


@router.put("/{group_id}/budget", response_model=BudgetSummaryOut, status_code=status.HTTP_200_OK)
def set_group_budget(
    group_id: int,
    payload: BudgetUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BudgetSummaryOut:
    """Create or update a group's budget in integer paise."""
    group = get_group_or_404(db, group_id)
    if group.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Group '{group.name}' is {group.status}; budget cannot be updated.",
        )
    require_group_member(db, group_id, current_user.id, active_only=True)

    budget = db.scalars(
        select(Budget).where(Budget.scope_type == "GROUP", Budget.scope_id == group_id)
    ).first()
    if budget is None:
        budget = Budget(
            scope_type="GROUP",
            scope_id=group_id,
            amount_paise=payload.amount_paise,
            period=payload.period,
        )
        db.add(budget)
    else:
        budget.amount_paise = payload.amount_paise
        budget.period = payload.period

    db.commit()
    return compute_budget_summary(db, group_id)
