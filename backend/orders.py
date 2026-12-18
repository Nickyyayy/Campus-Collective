"""Restaurants, menus, pickup points, order preview, simulated checkout, and history."""

import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload

from backend.auth import _parse_json_list, get_current_user
from backend.budget import compute_budget_summary
from backend.cart import build_cart_out, get_or_create_active_cart
from backend.database import get_db
from backend.food_memory import rebuild_group_food_memory
from backend.groups import get_group_or_404, require_group_member
from backend.models import (
    Cart,
    CartItem,
    Group,
    GroupMember,
    MenuItem,
    Order,
    OrderMember,
    PickupPoint,
    Restaurant,
    SpendingRecord,
    User,
)
from backend.rewards import sync_group_rewards
from backend.schemas import (
    DietaryWarningOut,
    MenuItemOut,
    OrderCreateRequest,
    OrderMemberOut,
    OrderOut,
    OrderPreviewOut,
    OrderPreviewRequest,
    PickupPointOut,
    RestaurantOut,
)

router = APIRouter(prefix="/api/v1", tags=["restaurants-and-orders"])


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _evaluate_dietary_warnings(
    db: Session,
    group_id: int,
    cart_items: list[CartItem],
) -> list[DietaryWarningOut]:
    """Validate active members' allergies and dietary restrictions against cart items."""
    members = db.scalars(
        select(GroupMember)
        .options(
            joinedload(GroupMember.user).joinedload(User.food_preferences),
        )
        .where(GroupMember.group_id == group_id, GroupMember.is_active.is_(True))
    ).all()

    warnings: list[DietaryWarningOut] = []
    for item in cart_items:
        item_tags = {t.upper() for t in _parse_json_list(item.menu_item.dietary_tags)}
        target_members = (
            [m for m in members if m.user_id == item.assigned_member_id]
            if item.assigned_member_id is not None
            else members
        )

        for gm in target_members:
            prefs = gm.user.food_preferences
            if prefs is None:
                continue
            member_diet = {t.upper() for t in _parse_json_list(prefs.dietary_tags)}
            member_allergies = {t.upper() for t in _parse_json_list(prefs.allergy_tags)}
            is_direct = item.assigned_member_id == gm.user_id
            severity = "BLOCKING" if is_direct else "WARNING"

            for allergy in sorted(member_allergies):
                allergen_tag = f"CONTAINS_{allergy}"
                if allergen_tag in item_tags:
                    warnings.append(
                        DietaryWarningOut(
                            severity=severity,
                            member_user_id=gm.user_id,
                            member_name=gm.user.name,
                            menu_item_id=item.menu_item_id,
                            menu_item_name=item.menu_item.name,
                            reason=(
                                f"{gm.user.name} has a {allergy} allergy and this dish "
                                f"contains {allergy.lower().replace('_', ' ')}."
                            ),
                        )
                    )
            if "VEG" in member_diet and "NON_VEG" in item_tags:
                warnings.append(
                    DietaryWarningOut(
                        severity=severity,
                        member_user_id=gm.user_id,
                        member_name=gm.user.name,
                        menu_item_id=item.menu_item_id,
                        menu_item_name=item.menu_item.name,
                        reason=f"{gm.user.name} is VEG while this item is NON_VEG.",
                    )
                )
            if "VEGAN" in member_diet and ("NON_VEG" in item_tags or "CONTAINS_DAIRY" in item_tags):
                warnings.append(
                    DietaryWarningOut(
                        severity=severity,
                        member_user_id=gm.user_id,
                        member_name=gm.user.name,
                        menu_item_id=item.menu_item_id,
                        menu_item_name=item.menu_item.name,
                        reason=f"{gm.user.name} follows a VEGAN diet while this item is non-vegan.",
                    )
                )
            if "GLUTEN_FREE" in member_diet and "GLUTEN_FREE" not in item_tags:
                warnings.append(
                    DietaryWarningOut(
                        severity=severity,
                        member_user_id=gm.user_id,
                        member_name=gm.user.name,
                        menu_item_id=item.menu_item_id,
                        menu_item_name=item.menu_item.name,
                        reason=f"{gm.user.name} requires GLUTEN_FREE items and this dish is not tagged GLUTEN_FREE.",
                    )
                )
    return warnings


def _pickup_to_out(pt: PickupPoint) -> PickupPointOut:
    return PickupPointOut(
        id=pt.id,
        name=pt.name,
        description=pt.description,
        is_active=pt.is_active,
    )


def _order_to_out(order: Order) -> OrderOut:
    members_out: list[OrderMemberOut] = []
    for om in order.order_members:
        u = om.user
        members_out.append(
            OrderMemberOut(
                user_id=u.id,
                name=u.name,
                display_name=u.profile.display_name if u.profile else u.name,
                contribution_paise=om.contribution_paise,
                item_summary=_parse_json_list(om.item_summary_json),
            )
        )
    return OrderOut(
        id=order.id,
        group_id=order.group_id,
        group_name=order.group.name,
        group_type=order.group.group_type,  # type: ignore[arg-type]
        cart_id=order.cart_id,
        placed_by_user_id=order.placed_by_user_id,
        placed_by_name=order.placed_by_user.name,
        status=order.status,
        subtotal_paise=order.subtotal_paise,
        total_paise=order.total_paise,
        pickup_point=_pickup_to_out(order.pickup_point),
        is_simulated=order.is_simulated,
        created_at=order.created_at,
        completed_at=order.completed_at,
        members=members_out,
    )


@router.get("/restaurants", response_model=list[RestaurantOut])
def list_restaurants(db: Session = Depends(get_db)) -> list[RestaurantOut]:
    """List seeded prototype restaurants."""
    restaurants = db.scalars(select(Restaurant).order_by(Restaurant.id.asc())).all()
    counts = dict(
        db.execute(
            select(MenuItem.restaurant_id, func.count(MenuItem.id)).group_by(MenuItem.restaurant_id)
        ).all()
    )
    return [
        RestaurantOut(
            id=r.id,
            name=r.name,
            cuisine=r.cuisine,
            description=r.description,
            is_demo_data=r.is_demo_data,
            item_count=int(counts.get(r.id, 0)),
        )
        for r in restaurants
    ]


@router.get("/restaurants/{restaurant_id}/menu", response_model=list[MenuItemOut])
def get_restaurant_menu(restaurant_id: int, db: Session = Depends(get_db)) -> list[MenuItemOut]:
    """List seeded menu items for a restaurant."""
    restaurant = db.scalars(select(Restaurant).where(Restaurant.id == restaurant_id)).first()
    if restaurant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found.")

    items = db.scalars(
        select(MenuItem)
        .where(MenuItem.restaurant_id == restaurant_id)
        .order_by(MenuItem.category.asc(), MenuItem.id.asc())
    ).all()

    return [
        MenuItemOut(
            id=item.id,
            restaurant_id=restaurant.id,
            restaurant_name=restaurant.name,
            cuisine=restaurant.cuisine,
            name=item.name,
            description=item.description,
            category=item.category,
            price_paise=item.price_paise,
            dietary_tags=_parse_json_list(item.dietary_tags),
            is_available=item.is_available,
            is_demo_data=restaurant.is_demo_data,
        )
        for item in items
    ]


@router.get("/pickup-points", response_model=list[PickupPointOut])
def list_pickup_points(db: Session = Depends(get_db)) -> list[PickupPointOut]:
    """List active campus pickup points."""
    pts = db.scalars(
        select(PickupPoint).where(PickupPoint.is_active.is_(True)).order_by(PickupPoint.id.asc())
    ).all()
    return [_pickup_to_out(pt) for pt in pts]


def _format_inr(paise: int) -> str:
    rupees = paise / 100
    return f"₹{rupees:.0f}" if paise % 100 == 0 else f"₹{rupees:.2f}"


def _build_order_preview(
    db: Session,
    group: Group,
    pickup_point_id: Optional[int],
) -> tuple[OrderPreviewOut, Cart | None, PickupPoint | None]:
    cart = get_or_create_active_cart(db, group, create_if_missing=False)
    cart_out = build_cart_out(db, group.id, cart)
    validation_errors: list[str] = []
    price_change_warnings: list[str] = []

    if group.status != "ACTIVE":
        validation_errors.append(f"Group is {group.status} and cannot place new orders.")

    if cart is None or not cart.items:
        validation_errors.append("Shared cart is empty. Add at least one item before checkout.")

    active_member_ids = set(
        db.scalars(
            select(GroupMember.user_id).where(
                GroupMember.group_id == group.id,
                GroupMember.is_active.is_(True),
            )
        ).all()
    )

    for ci in cart.items if cart else []:
        if not ci.menu_item.is_available:
            validation_errors.append(f"'{ci.menu_item.name}' is no longer available.")
        current_price = int(ci.menu_item.price_paise)
        snapshot_price = int(ci.unit_price_paise)
        if current_price != snapshot_price:
            msg = (
                f"Price changed for '{ci.menu_item.name}' "
                f"({_format_inr(snapshot_price)} → {_format_inr(current_price)}). "
                "Sync cart prices before checkout."
            )
            price_change_warnings.append(msg)
            validation_errors.append(msg)
        if ci.assigned_member_id is not None and ci.assigned_member_id not in active_member_ids:
            assignee_label = ci.assigned_member.name if ci.assigned_member else f"User #{ci.assigned_member_id}"
            validation_errors.append(
                f"'{ci.menu_item.name}' is assigned to {assignee_label}, who is no longer an active member. "
                "Reassign or remove it before checkout."
            )

    pickup_point: Optional[PickupPoint] = None
    if pickup_point_id is None:
        validation_errors.append("Select a common campus pickup point.")
    else:
        pickup_point = db.scalars(
            select(PickupPoint).where(
                PickupPoint.id == pickup_point_id,
                PickupPoint.is_active.is_(True),
            )
        ).first()
        if pickup_point is None:
            validation_errors.append("Selected campus pickup point is invalid or inactive.")

    dietary_warnings = _evaluate_dietary_warnings(db, group.id, list(cart.items) if cart else [])
    for dw in dietary_warnings:
        if dw.severity == "BLOCKING":
            validation_errors.append(f"Dietary conflict on assigned item: {dw.reason}")

    budget_summary = compute_budget_summary(db, group.id, active_cart_paise=cart_out.total_paise)

    preview = OrderPreviewOut(
        group_id=group.id,
        group_name=group.name,
        group_type=group.group_type,  # type: ignore[arg-type]
        can_checkout=len(validation_errors) == 0,
        is_simulated=True,
        pickup_point=_pickup_to_out(pickup_point) if pickup_point else None,
        items=cart_out.items,
        member_contributions=cart_out.member_contributions,
        subtotal_paise=cart_out.subtotal_paise,
        total_paise=cart_out.total_paise,
        budget_warnings=budget_summary.warnings,
        price_change_warnings=price_change_warnings,
        dietary_warnings=dietary_warnings,
        validation_errors=validation_errors,
    )
    return preview, cart, pickup_point


@router.post("/groups/{group_id}/orders/preview", response_model=OrderPreviewOut)
def preview_order(
    group_id: int,
    payload: OrderPreviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderPreviewOut:
    """Validate cart, membership, availability, pickup point, budget, and dietary rules."""
    group = get_group_or_404(db, group_id)
    require_group_member(db, group_id, current_user.id, active_only=True)
    preview, _, _ = _build_order_preview(db, group, payload.pickup_point_id)
    return preview


@router.post("/groups/{group_id}/orders", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def place_simulated_order(
    group_id: int,
    payload: OrderCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    """Complete a simulated group checkout and persist order + member contributions."""
    if not payload.confirm_simulated_checkout:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Simulated checkout confirmation flag must be true.",
        )

    group = get_group_or_404(db, group_id)
    require_group_member(db, group_id, current_user.id, active_only=True)
    preview, cart, pickup_point = _build_order_preview(db, group, payload.pickup_point_id)

    if not preview.can_checkout or cart is None or pickup_point is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="; ".join(preview.validation_errors) or "Order validation failed.",
        )

    # Atomically transition cart ACTIVE -> CHECKED_OUT to prevent duplicate/double-click checkouts
    updated_rows = db.execute(
        update(Cart)
        .where(Cart.id == cart.id, Cart.status == "ACTIVE")
        .values(status="CHECKED_OUT")
    ).rowcount
    if updated_rows != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This cart has already been checked out or cancelled.",
        )

    now = _utc_now()
    order = Order(
        group_id=group.id,
        cart_id=cart.id,
        placed_by_user_id=current_user.id,
        status="COMPLETED",
        subtotal_paise=preview.subtotal_paise,
        total_paise=preview.total_paise,
        pickup_point_id=pickup_point.id,
        is_simulated=True,
        created_at=now,
        completed_at=now,
    )
    db.add(order)
    db.flush()

    for contrib in preview.member_contributions:
        if contrib.item_based_paise > 0 or contrib.items:
            db.add(
                OrderMember(
                    order_id=order.id,
                    user_id=contrib.user_id,
                    contribution_paise=contrib.item_based_paise,
                    item_summary_json=json.dumps(contrib.items),
                )
            )
            if contrib.item_based_paise > 0:
                db.add(
                    SpendingRecord(
                        group_id=group.id,
                        order_id=order.id,
                        user_id=contrib.user_id,
                        amount_paise=contrib.item_based_paise,
                        created_at=now,
                    )
                )

    if group.group_type == "PERMANENT":
        db.add(Cart(group_id=group.id, status="ACTIVE"))
        db.flush()
        rebuild_group_food_memory(db, group.id)
    else:
        db.flush()

    sync_group_rewards(db, group.id, commit=False)
    db.commit()

    created = db.scalars(
        select(Order)
        .options(
            joinedload(Order.group),
            joinedload(Order.placed_by_user),
            joinedload(Order.pickup_point),
            joinedload(Order.order_members).joinedload(OrderMember.user).joinedload(User.profile),
        )
        .where(Order.id == order.id)
    ).first()
    assert created is not None
    return _order_to_out(created)


@router.get("/groups/{group_id}/history", response_model=list[OrderOut])
def get_group_order_history(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrderOut]:
    """List completed orders for a group."""
    get_group_or_404(db, group_id)
    require_group_member(db, group_id, current_user.id, active_only=False)

    orders = db.scalars(
        select(Order)
        .options(
            joinedload(Order.group),
            joinedload(Order.placed_by_user),
            joinedload(Order.pickup_point),
            joinedload(Order.order_members).joinedload(OrderMember.user).joinedload(User.profile),
        )
        .where(Order.group_id == group_id, Order.status == "COMPLETED")
        .order_by(Order.completed_at.desc(), Order.id.desc())
    ).unique().all()

    return [_order_to_out(o) for o in orders]


@router.get("/orders/recent", response_model=list[OrderOut])
def get_recent_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrderOut]:
    """List recent completed orders across all groups the current user belongs to."""
    group_ids = list(
        db.scalars(
            select(GroupMember.group_id)
            .where(GroupMember.user_id == current_user.id)
            .distinct()
        ).all()
    )
    if not group_ids:
        return []

    orders = db.scalars(
        select(Order)
        .options(
            joinedload(Order.group),
            joinedload(Order.placed_by_user),
            joinedload(Order.pickup_point),
            joinedload(Order.order_members).joinedload(OrderMember.user).joinedload(User.profile),
        )
        .where(Order.group_id.in_(group_ids), Order.status == "COMPLETED")
        .order_by(Order.completed_at.desc(), Order.id.desc())
        .limit(10)
    ).unique().all()

    return [_order_to_out(o) for o in orders]
