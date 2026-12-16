"""Stage 2 Group Recommendation Engine & Stage 1-compatible Rewards stub.

Enforces all non-negotiable product rules:
- PERMANENT groups with 0 completed orders return NOT_ENOUGH_HISTORY (manual first order).
- PERMANENT groups with >=1 completed orders use Group Food Memory + current active members.
- TEMPORARY groups use current active members only and never create/use persistent memory.
- Active members' allergies & dietary restrictions are hard exclusions that memory never overrides.
- All candidates come strictly from actual seeded MenuItems.
- Computational scoring & ranking run through C++17 (or parity Python fallback via cpp_bridge).
- Optional LLM adapter explains ranked candidates only and falls back deterministically.
"""

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.ai_service import (
    ExplanationCandidate,
    GroupExplanationContext,
    generate_candidate_explanations,
)
from backend.auth import _parse_json_list, get_current_user
from backend.budget import compute_budget_summary
from backend.cpp_bridge import (
    ENGINE_BACKEND,
    MemberPreferenceData,
    MenuCandidateData,
    rank_candidates,
)
from backend.database import get_db
from backend.food_memory import classify_meal_time, load_or_sync_group_food_memory
from backend.groups import get_group_or_404, require_group_member
from backend.models import Budget, GroupMember, MenuItem, Order, User
from backend.schemas import (
    RecommendationItemOut,
    RecommendationRequest,
    RecommendationResponse,
    RewardsResponse,
)

router = APIRouter(prefix="/api/v1/groups", tags=["recommendations"])


def _safe_json_load(raw: str, default: Any) -> Any:
    try:
        return json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return default


@router.post("/{group_id}/recommendations", response_model=RecommendationResponse)
def get_group_recommendations(
    group_id: int,
    payload: RecommendationRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    """Generate group-level food recommendations from seeded menus, C++ ranking, and optional LLM."""
    group = get_group_or_404(db, group_id)
    require_group_member(db, group_id, current_user.id, active_only=True)

    if group.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Group '{group.name}' is {group.status}; recommendations are unavailable.",
        )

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
            meal_occasion=None,
            engine_backend=ENGINE_BACKEND,
            ai_provider_used="none",
        )

    req = payload or RecommendationRequest()
    meal_occasion = (
        req.meal_occasion.strip().upper()
        if req.meal_occasion and req.meal_occasion.strip()
        else classify_meal_time(None)
    )
    season_signal = (req.season or req.context_note or "").strip()

    # Load active group members and their CURRENT restrictions/preferences
    active_members = list(
        db.scalars(
            select(GroupMember)
            .options(joinedload(GroupMember.user).joinedload(User.food_preferences))
            .where(GroupMember.group_id == group_id, GroupMember.is_active.is_(True))
            .order_by(GroupMember.joined_at.asc())
        ).all()
    )

    member_user_ids = [gm.user_id for gm in active_members]
    user_budgets = {}
    if member_user_ids:
        for b in db.scalars(
            select(Budget).where(
                Budget.scope_type == "USER",
                Budget.scope_id.in_(member_user_ids),
            )
        ).all():
            user_budgets[b.scope_id] = int(b.amount_paise)

    member_inputs: list[MemberPreferenceData] = []
    for gm in active_members:
        prefs = gm.user.food_preferences
        member_inputs.append(
            MemberPreferenceData(
                user_id=gm.user_id,
                cuisine_preferences=_parse_json_list(prefs.cuisine_preferences) if prefs else [],
                dietary_tags=_parse_json_list(prefs.dietary_tags) if prefs else [],
                allergy_tags=_parse_json_list(prefs.allergy_tags) if prefs else [],
                dislikes=_parse_json_list(prefs.dislikes) if prefs else [],
                budget_limit_paise=user_budgets.get(gm.user_id, -1),
            )
        )

    # Load Group Food Memory ONLY for eligible permanent groups
    memory_used = False
    item_order_counts: dict[int, int] = {}
    restaurant_order_counts: dict[int, int] = {}
    cuisine_share_map: dict[str, float] = {}
    most_recent_dishes: set[str] = set()

    if group.group_type == "PERMANENT" and completed_count >= 1:
        memory = load_or_sync_group_food_memory(db, group)
        if memory is not None and memory.completed_order_count >= 1:
            memory_used = True
            for d in _safe_json_load(memory.dish_summary_json, []):
                item_order_counts[int(d["menu_item_id"])] = int(d.get("order_count", 0))
            for r in _safe_json_load(memory.restaurant_summary_json, []):
                restaurant_order_counts[int(r["restaurant_id"])] = int(r.get("order_count", 0))
            for c in _safe_json_load(memory.cuisine_summary_json, []):
                cuisine_share_map[str(c["cuisine"]).lower()] = float(c.get("share_percent", 0.0)) / 100.0
            recent = _safe_json_load(memory.recent_choices_json, [])
            if recent:
                most_recent_dishes = {str(name) for name in recent[0].get("dishes", [])}

    # Budget context
    budget_summary = compute_budget_summary(db, group_id)
    has_budget = budget_summary.has_budget
    remaining_budget_paise = (
        int(budget_summary.remaining_with_cart_paise)
        if has_budget and budget_summary.remaining_with_cart_paise is not None
        else 0
    )

    # Seeded menu items (truthful local catalog only)
    menu_items = list(
        db.scalars(
            select(MenuItem)
            .options(joinedload(MenuItem.restaurant))
            .where(MenuItem.is_available.is_(True))
            .order_by(MenuItem.id.asc())
        ).all()
    )

    menu_lookup = {mi.id: mi for mi in menu_items}
    candidates = [
        MenuCandidateData(
            menu_item_id=mi.id,
            restaurant_id=mi.restaurant_id,
            name=mi.name,
            restaurant_name=mi.restaurant.name,
            cuisine=mi.restaurant.cuisine,
            category=mi.category,
            price_paise=mi.price_paise,
            dietary_tags=_parse_json_list(mi.dietary_tags),
            is_available=mi.is_available,
            memory_item_count=item_order_counts.get(mi.id, 0) if memory_used else 0,
            memory_restaurant_count=restaurant_order_counts.get(mi.restaurant_id, 0)
            if memory_used
            else 0,
            memory_cuisine_share=cuisine_share_map.get(mi.restaurant.cuisine.lower(), 0.0)
            if memory_used
            else 0.0,
            ordered_most_recently=(mi.name in most_recent_dishes) if memory_used else False,
        )
        for mi in menu_items
    ]

    eligibility_reason = (
        f"Permanent group with {completed_count} completed order(s): "
        "using Group Food Memory + current active members' restrictions."
        if memory_used
        else "Temporary group: using current active members' preferences & restrictions only (no persistent memory)."
    )

    ranked = rank_candidates(
        candidates=candidates,
        members=member_inputs,
        remaining_budget_paise=remaining_budget_paise,
        has_budget=has_budget,
        meal_occasion=meal_occasion,
        memory_used=memory_used,
        season_context=season_signal,
        max_results=req.max_results,
    )

    if not ranked:
        budget_note = (
            f" and remaining budget of ₹{max(0, remaining_budget_paise) / 100:.0f}"
            if has_budget
            else ""
        )
        return RecommendationResponse(
            status="NO_VALID_CANDIDATES",
            eligibility_reason=eligibility_reason,
            memory_used=memory_used,
            generated_at=now,
            recommendations=[],
            reason=(
                f"No seeded menu items satisfy all {len(member_inputs)} active member(s)' "
                f"dietary/allergy exclusions{budget_note}."
            ),
            meal_occasion=meal_occasion,
            engine_backend=ENGINE_BACKEND,
            ai_provider_used="none",
        )

    exp_candidates = [
        ExplanationCandidate(
            menu_item_id=r.menu_item_id,
            name=menu_lookup[r.menu_item_id].name,
            restaurant_name=menu_lookup[r.menu_item_id].restaurant.name,
            price_paise=menu_lookup[r.menu_item_id].price_paise,
            group_score=r.group_score,
            cuisine=menu_lookup[r.menu_item_id].restaurant.cuisine,
            reason_tags=tuple(r.reason_tags),
        )
        for r in ranked
    ]
    exp_context = GroupExplanationContext(
        group_type=group.group_type,
        member_count=len(member_inputs),
        meal_occasion=meal_occasion,
        memory_used=memory_used,
        has_budget=has_budget,
        remaining_budget_paise=remaining_budget_paise if has_budget else None,
    )
    explanations, used_llm, provider_label = generate_candidate_explanations(
        exp_candidates, exp_context
    )

    recommendations_out = [
        RecommendationItemOut(
            menu_item_id=r.menu_item_id,
            name=menu_lookup[r.menu_item_id].name,
            restaurant_name=menu_lookup[r.menu_item_id].restaurant.name,
            price_paise=menu_lookup[r.menu_item_id].price_paise,
            group_score=r.group_score,
            explanation=explanations.get(
                r.menu_item_id,
                f"{menu_lookup[r.menu_item_id].name} fits the group's preferences and budget.",
            ),
            cuisine=menu_lookup[r.menu_item_id].restaurant.cuisine,
            category=menu_lookup[r.menu_item_id].category,
            dietary_tags=_parse_json_list(menu_lookup[r.menu_item_id].dietary_tags),
            budget_suitable=r.budget_suitable,
            repetition_penalized=("REPETITION_PENALIZED" in r.reason_tags),
        )
        for r in ranked
    ]

    summary_reason = (
        f"Ranked {len(recommendations_out)} group-safe options for {meal_occasion.lower().replace('_', ' ')} "
        f"across {len(member_inputs)} active member(s) "
        f"({'with Group Food Memory' if memory_used else 'without persistent memory'})."
    )

    return RecommendationResponse(
        status="READY",
        eligibility_reason=eligibility_reason,
        memory_used=memory_used,
        generated_at=now,
        recommendations=recommendations_out,
        reason=summary_reason,
        meal_occasion=meal_occasion,
        engine_backend=ENGINE_BACKEND,
        ai_provider_used=provider_label if used_llm else "none",
    )


@router.get("/{group_id}/rewards", response_model=RewardsResponse)
def get_group_rewards(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RewardsResponse:
    """Stage 1 placeholder for simulated collective milestones (deferred to Stage 3)."""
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
        message="Simulated collective milestone rewards are deferred to Stage 3.",
    )
