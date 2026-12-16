"""Stage 2 Group Food Memory contract stub (Stage 1 placeholder)."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.groups import get_group_or_404, require_group_member
from backend.models import Order, User
from backend.schemas import FoodMemoryOut

router = APIRouter(prefix="/api/v1/groups", tags=["stage2-contracts"])


@router.get("/{group_id}/food-memory", response_model=FoodMemoryOut)
def get_food_memory_status(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FoodMemoryOut:
    """Return Stage 1 placeholder for Group Food Memory."""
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
        return FoodMemoryOut(
            group_id=group.id,
            group_type="TEMPORARY",
            status="NOT_APPLICABLE_TEMPORARY",
            completed_order_count=completed_count,
            memory_available=False,
            message=(
                "Temporary groups do not build or retain persistent Group Food Memory. "
                "Future Stage 2 recommendations for temporary groups will only use active members' current preferences."
            ),
        )

    return FoodMemoryOut(
        group_id=group.id,
        group_type="PERMANENT",
        status="NOT_IMPLEMENTED",
        completed_order_count=completed_count,
        memory_available=False,
        message=(
            "Group Food Memory analytics and AI preference summaries will be implemented in Stage 2. "
            "Completed permanent-group orders saved in Stage 1 will seed this memory."
        ),
    )
