"""Stage 2 Group Recommendations & Collective Rewards contract stubs."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.groups import get_group_or_404, require_group_member
from backend.models import Order, User
from backend.schemas import RecommendationRequest, RecommendationResponse, RewardsResponse

router = APIRouter(prefix="/api/v1/groups", tags=["stage2-contracts"])


@router.post("/{group_id}/recommendations", response_model=RecommendationResponse)
def get_group_recommendations(
    group_id: int,
    _payload: RecommendationRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    """Establish stable Stage 2 recommendation contract while enforcing Stage 1 eligibility rules."""
    group = get_group_or_404(db, group_id)
    require_group_member(db, group_id, current_user.id, active_only=True)

    completed_count = int(
        db.scalar(
            select(func.count(Order.id)).where(
                Order.group_id == group_id,
                Order.status == "COMPLETED",
            )
        )
        or 0
    )

    now = datetime.now(timezone.utc)
    if group.group_type == "PERMANENT" and completed_count == 0:
        return RecommendationResponse(
            status="NOT_ENOUGH_HISTORY",
            eligibility_reason=(
                "Permanent group has 0 completed orders. The first order must be selected manually; "
                "recommendations become eligible from the second order onward."
            ),
            memory_used=False,
            generated_at=now,
            recommendations=[],
            reason="First permanent-group order is manual by product rule.",
        )

    return RecommendationResponse(
        status="NOT_IMPLEMENTED",
        eligibility_reason="Stage 2 C++17 ranking and recommendation engine is not yet implemented.",
        memory_used=False,
        generated_at=now,
        recommendations=[],
        reason="Recommendation generation is deferred to Stage 2.",
    )


@router.get("/{group_id}/rewards", response_model=RewardsResponse)
def get_group_rewards(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RewardsResponse:
    """Stage 1 placeholder for simulated collective milestones."""
    get_group_or_404(db, group_id)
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

    return RewardsResponse(
        group_id=group_id,
        status="NOT_IMPLEMENTED",
        completed_order_count=completed_count,
        message="Simulated collective milestone rewards will be implemented in Stage 2.",
    )
