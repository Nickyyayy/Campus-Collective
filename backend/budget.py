"""Group budget management and completed-order spending calculations."""

from typing import Optional

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.groups import get_group_or_404, require_group_member
from backend.models import Budget, Cart, CartItem, Order, User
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


def compute_budget_summary(
    db: Session,
    group_id: int,
    active_cart_paise: Optional[int] = None,
) -> BudgetSummaryOut:
    """Compute completed spending from orders (source of truth) and budget warnings."""
    budget = db.scalars(
        select(Budget).where(Budget.scope_type == "GROUP", Budget.scope_id == group_id)
    ).first()

    completed_spent = int(
        db.scalar(
            select(func.coalesce(func.sum(Order.total_paise), 0)).where(
                Order.group_id == group_id,
                Order.status == "COMPLETED",
            )
        )
        or 0
    )

    cart_paise = (
        active_cart_paise
        if active_cart_paise is not None
        else _active_cart_total_paise(db, group_id)
    )

    if budget is None:
        return BudgetSummaryOut(
            group_id=group_id,
            has_budget=False,
            amount_paise=None,
            period=None,
            completed_spent_paise=completed_spent,
            active_cart_paise=cart_paise,
            remaining_after_completed_paise=None,
            remaining_with_cart_paise=None,
            warnings=[],
        )

    remaining_after_completed = budget.amount_paise - completed_spent
    remaining_with_cart = budget.amount_paise - (completed_spent + cart_paise)
    warnings: list[str] = []

    if remaining_with_cart < 0:
        over_by = abs(remaining_with_cart)
        warnings.append(
            f"Projected spend exceeds the group budget of {_format_inr(budget.amount_paise)} "
            f"by {_format_inr(over_by)}."
        )
    elif budget.amount_paise > 0 and (completed_spent + cart_paise) >= int(budget.amount_paise * 0.85):
        warnings.append(
            f"Approaching group budget limit ({_format_inr(remaining_with_cart)} remaining)."
        )

    return BudgetSummaryOut(
        group_id=group_id,
        has_budget=True,
        amount_paise=budget.amount_paise,
        period=budget.period,
        completed_spent_paise=completed_spent,
        active_cart_paise=cart_paise,
        remaining_after_completed_paise=remaining_after_completed,
        remaining_with_cart_paise=remaining_with_cart,
        warnings=warnings,
    )


@router.get("/{group_id}/budget", response_model=BudgetSummaryOut)
def get_group_budget(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BudgetSummaryOut:
    """Retrieve group budget summary, completed spend, and basic affordability warnings."""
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
    get_group_or_404(db, group_id)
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
