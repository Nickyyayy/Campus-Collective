"""Group lifecycle and membership endpoints for Swiggy Campus Collective."""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.auth import get_current_user, _parse_json_list
from backend.database import get_db
from backend.models import Budget, Cart, Group, GroupMember, Order, User
from backend.rewards import TOTAL_MILESTONES, count_achieved_rewards
from backend.schemas import (
    FoodPreferencesOut,
    GroupCloseResponse,
    GroupCreateRequest,
    GroupDetailOut,
    GroupJoinRequest,
    GroupMemberOut,
    GroupSummaryOut,
)

router = APIRouter(prefix="/api/v1/groups", tags=["groups"])

_JOIN_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _generate_unique_join_code(db: Session, length: int = 6) -> str:
    """Generate a unique short uppercase join code."""
    for _ in range(25):
        code = "".join(secrets.choice(_JOIN_CODE_ALPHABET) for _ in range(length))
        exists = db.scalars(select(Group.id).where(Group.join_code == code)).first()
        if exists is None:
            return code
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Could not generate a unique join code.",
    )


def _sync_expiry_if_needed(group: Group, db: Session) -> None:
    """Mark expired temporary groups as EXPIRED if their expiry timestamp has passed."""
    if group.status == "ACTIVE" and group.expires_at is not None:
        exp = group.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp <= _utc_now():
            group.status = "EXPIRED"
            group.closed_at = _utc_now()
            db.commit()
            db.refresh(group)


def get_group_or_404(db: Session, group_id: int) -> Group:
    group = db.scalars(select(Group).where(Group.id == group_id)).first()
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found.")
    _sync_expiry_if_needed(group, db)
    return group


def require_group_member(
    db: Session,
    group_id: int,
    user_id: int,
    active_only: bool = True,
) -> GroupMember:
    stmt = select(GroupMember).where(
        GroupMember.group_id == group_id,
        GroupMember.user_id == user_id,
    )
    if active_only:
        stmt = stmt.where(GroupMember.is_active.is_(True))
    membership = db.scalars(stmt).first()
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not an active member of this group.",
        )
    return membership


def _group_stats(db: Session, group_id: int) -> tuple[int, int, int, Optional[int]]:
    active_members = db.scalar(
        select(func.count(GroupMember.id)).where(
            GroupMember.group_id == group_id,
            GroupMember.is_active.is_(True),
        )
    ) or 0

    completed_orders = db.scalar(
        select(func.count(Order.id)).where(
            Order.group_id == group_id,
            Order.status == "COMPLETED",
        )
    ) or 0

    total_spent = db.scalar(
        select(func.coalesce(func.sum(Order.total_paise), 0)).where(
            Order.group_id == group_id,
            Order.status == "COMPLETED",
        )
    ) or 0

    budget = db.scalars(
        select(Budget).where(Budget.scope_type == "GROUP", Budget.scope_id == group_id)
    ).first()

    return int(active_members), int(completed_orders), int(total_spent), (
        budget.amount_paise if budget is not None else None
    )


def _to_group_summary(db: Session, group: Group) -> GroupSummaryOut:
    active_count, completed_count, total_spent, budget_paise = _group_stats(db, group.id)
    return GroupSummaryOut(
        id=group.id,
        name=group.name,
        group_type=group.group_type,  # type: ignore[arg-type]
        join_code=group.join_code,
        created_by=group.created_by,
        status=group.status,  # type: ignore[arg-type]
        created_at=group.created_at,
        expires_at=group.expires_at,
        closed_at=group.closed_at,
        active_member_count=active_count,
        completed_order_count=completed_count,
        total_spent_paise=total_spent,
        budget_paise=budget_paise,
        achieved_reward_count=count_achieved_rewards(db, group.id),
        total_rewards_count=TOTAL_MILESTONES,
    )


def _recommendation_eligibility(group_type: str, completed_order_count: int) -> tuple[bool, str]:
    if group_type == "TEMPORARY":
        return (
            True,
            "Temporary group: recommendations use currently joined members' "
            "preferences only (no persistent Group Food Memory).",
        )
    if completed_order_count == 0:
        return (
            False,
            "Permanent group first order must be manually selected. "
            "Group recommendations become eligible from the second order onward.",
        )
    return (
        True,
        "Permanent group with completed order history: eligible for Group Food Memory recommendations.",
    )


def build_group_detail(db: Session, group: Group) -> GroupDetailOut:
    summary = _to_group_summary(db, group)
    members_stmt = (
        select(GroupMember)
        .options(
            joinedload(GroupMember.user).joinedload(User.profile),
            joinedload(GroupMember.user).joinedload(User.food_preferences),
        )
        .where(GroupMember.group_id == group.id, GroupMember.is_active.is_(True))
        .order_by(GroupMember.joined_at.asc())
    )
    active_members = db.scalars(members_stmt).all()

    member_outs: list[GroupMemberOut] = []
    for m in active_members:
        u = m.user
        prefs = u.food_preferences
        member_outs.append(
            GroupMemberOut(
                id=m.id,
                user_id=u.id,
                username=u.username,
                name=u.name,
                display_name=u.profile.display_name if u.profile else u.name,
                role=m.role,
                is_active=m.is_active,
                joined_at=m.joined_at,
                left_at=m.left_at,
                food_preferences=FoodPreferencesOut(
                    cuisine_preferences=_parse_json_list(prefs.cuisine_preferences) if prefs else [],
                    dietary_tags=_parse_json_list(prefs.dietary_tags) if prefs else [],
                    allergy_tags=_parse_json_list(prefs.allergy_tags) if prefs else [],
                    dislikes=_parse_json_list(prefs.dislikes) if prefs else [],
                    updated_at=prefs.updated_at if prefs else None,
                ),
            )
        )

    eligible, reason = _recommendation_eligibility(group.group_type, summary.completed_order_count)
    return GroupDetailOut(
        **summary.model_dump(),
        members=member_outs,
        recommendation_eligible=eligible,
        recommendation_eligibility_reason=reason,
    )


@router.get("", response_model=list[GroupSummaryOut])
def list_my_groups(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[GroupSummaryOut]:
    """List groups where the current user has an active or historical membership."""
    stmt = (
        select(Group)
        .join(GroupMember, GroupMember.group_id == Group.id)
        .where(GroupMember.user_id == current_user.id)
        .distinct()
        .order_by(Group.created_at.desc())
    )
    groups = db.scalars(stmt).all()
    for g in groups:
        _sync_expiry_if_needed(g, db)
    return [_to_group_summary(db, g) for g in groups]


@router.post("", response_model=GroupDetailOut, status_code=status.HTTP_201_CREATED)
def create_group(
    payload: GroupCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GroupDetailOut:
    """Create a TEMPORARY or PERMANENT group and add the creator as ADMIN."""
    clean_name = payload.name.strip()
    if len(clean_name) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Group name must be at least 2 characters.",
        )

    join_code = _generate_unique_join_code(db)
    expires_at = _utc_now() + timedelta(hours=12) if payload.group_type == "TEMPORARY" else None

    group = Group(
        name=clean_name,
        group_type=payload.group_type,
        join_code=join_code,
        created_by=current_user.id,
        status="ACTIVE",
        expires_at=expires_at,
    )
    db.add(group)
    db.flush()

    db.add(
        GroupMember(
            group_id=group.id,
            user_id=current_user.id,
            role="ADMIN",
            is_active=True,
        )
    )
    db.add(Cart(group_id=group.id, status="ACTIVE"))

    if payload.budget_paise is not None:
        db.add(
            Budget(
                scope_type="GROUP",
                scope_id=group.id,
                amount_paise=payload.budget_paise,
                period=payload.budget_period,
            )
        )

    db.commit()
    db.refresh(group)
    return build_group_detail(db, group)


@router.post("/join", response_model=GroupDetailOut)
def join_group(
    payload: GroupJoinRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GroupDetailOut:
    """Join an active group by join_code. Rejects closed/expired groups and duplicate active membership."""
    code = payload.join_code.strip().upper()
    group = db.scalars(select(Group).where(Group.join_code == code)).first()
    if group is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No group found with join code '{code}'.",
        )

    _sync_expiry_if_needed(group, db)
    if group.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot join group '{group.name}' because it is {group.status}.",
        )

    existing_active = db.scalars(
        select(GroupMember).where(
            GroupMember.group_id == group.id,
            GroupMember.user_id == current_user.id,
            GroupMember.is_active.is_(True),
        )
    ).first()
    if existing_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You are already an active member of this group.",
        )

    db.add(
        GroupMember(
            group_id=group.id,
            user_id=current_user.id,
            role="MEMBER",
            is_active=True,
        )
    )
    db.commit()
    db.refresh(group)
    return build_group_detail(db, group)


@router.get("/{group_id}", response_model=GroupDetailOut)
def get_group_detail(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GroupDetailOut:
    """Retrieve group details and active members."""
    group = get_group_or_404(db, group_id)
    require_group_member(db, group_id, current_user.id, active_only=False)
    return build_group_detail(db, group)


@router.post("/{group_id}/close", response_model=GroupCloseResponse)
def close_temporary_group(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GroupCloseResponse:
    """Close a TEMPORARY group after its order lifecycle."""
    group = get_group_or_404(db, group_id)
    require_group_member(db, group_id, current_user.id, active_only=True)

    if group.group_type != "TEMPORARY":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only TEMPORARY groups can be closed. PERMANENT groups remain open for recurring orders.",
        )

    if group.status == "EXPIRED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Temporary group has already expired and cannot be closed.",
        )

    if group.status == "CLOSED":
        return GroupCloseResponse(
            id=group.id,
            name=group.name,
            group_type=group.group_type,  # type: ignore[arg-type]
            status=group.status,  # type: ignore[arg-type]
            closed_at=group.closed_at,
            message="Temporary group is already closed.",
        )

    now = _utc_now()
    group.status = "CLOSED"
    group.closed_at = now

    open_carts = db.scalars(
        select(Cart).where(Cart.group_id == group.id, Cart.status == "ACTIVE")
    ).all()
    for c in open_carts:
        c.status = "CANCELLED"

    db.commit()
    db.refresh(group)
    return GroupCloseResponse(
        id=group.id,
        name=group.name,
        group_type=group.group_type,  # type: ignore[arg-type]
        status=group.status,  # type: ignore[arg-type]
        closed_at=group.closed_at,
        message="Temporary group closed. No persistent Group Food Memory was created.",
    )
