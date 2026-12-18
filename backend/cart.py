"""Shared group cart and backend member-contribution splitting endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.auth import _parse_json_list, get_current_user
from backend.cpp_bridge import LineItemData, calculate_member_splits
from backend.database import get_db
from backend.groups import get_group_or_404, require_group_member
from backend.models import Cart, CartItem, Group, GroupMember, MenuItem, User
from backend.schemas import (
    CartItemCreate,
    CartItemOut,
    CartItemUpdate,
    CartOut,
    CartSplitOut,
    MemberContributionOut,
)

router = APIRouter(prefix="/api/v1/groups", tags=["cart"])


def get_or_create_active_cart(db: Session, group: Group, create_if_missing: bool = True) -> Cart | None:
    """Return the active cart for a group, creating one if the group is ACTIVE."""
    cart = db.scalars(
        select(Cart)
        .options(
            joinedload(Cart.items).joinedload(CartItem.menu_item).joinedload(MenuItem.restaurant),
            joinedload(Cart.items).joinedload(CartItem.added_by_user).joinedload(User.profile),
            joinedload(Cart.items).joinedload(CartItem.assigned_member).joinedload(User.profile),
        )
        .where(Cart.group_id == group.id, Cart.status == "ACTIVE")
        .order_by(Cart.id.desc())
    ).first()

    if cart is None and create_if_missing and group.status == "ACTIVE":
        cart = Cart(group_id=group.id, status="ACTIVE")
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def _require_active_group(group: Group) -> None:
    if group.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Group '{group.name}' is {group.status}; cart modifications are disabled.",
        )


def _load_active_group_members(db: Session, group_id: int) -> list[GroupMember]:
    return list(
        db.scalars(
            select(GroupMember)
            .options(joinedload(GroupMember.user).joinedload(User.profile))
            .where(GroupMember.group_id == group_id, GroupMember.is_active.is_(True))
            .order_by(GroupMember.joined_at.asc())
        ).all()
    )


def calculate_contributions(
    db: Session,
    group_id: int,
    cart_items: list[CartItem],
) -> tuple[int, list[MemberContributionOut]]:
    """Calculate item-based member totals (primary) and equal-split reference (secondary).

    Uses C++17 engine (or parity Python fallback) with integer paise.
    """
    active_members = _load_active_group_members(db, group_id)
    active_ids = [gm.user_id for gm in active_members]
    user_lookup: dict[int, tuple[str, str]] = {}
    items_by_user: dict[int, list[str]] = {}

    for gm in active_members:
        u = gm.user
        user_lookup[u.id] = (u.name, u.profile.display_name if u.profile else u.name)
        items_by_user[u.id] = []

    line_items: list[LineItemData] = []
    for item in cart_items:
        payer_id = item.assigned_member_id if item.assigned_member_id is not None else item.added_by_user_id
        if payer_id not in user_lookup:
            payer = item.assigned_member if item.assigned_member_id is not None else item.added_by_user
            user_lookup[payer_id] = (
                payer.name,
                payer.profile.display_name if payer.profile else payer.name,
            )
            items_by_user[payer_id] = []
        items_by_user[payer_id].append(f"{item.quantity}x {item.menu_item.name}")
        line_items.append(
            LineItemData(
                payer_member_id=payer_id,
                unit_price_paise=item.unit_price_paise,
                quantity=item.quantity,
            )
        )

    split_summary = calculate_member_splits(active_ids, line_items)
    contributions = [
        MemberContributionOut(
            user_id=ms.user_id,
            name=user_lookup[ms.user_id][0],
            display_name=user_lookup[ms.user_id][1],
            item_based_paise=ms.item_based_paise,
            equal_split_paise=ms.equal_split_paise,
            items=items_by_user.get(ms.user_id, []),
        )
        for ms in split_summary.member_splits
    ]
    return split_summary.subtotal_paise, contributions


def build_cart_out(db: Session, group_id: int, cart: Cart | None) -> CartOut:
    if cart is None:
        return CartOut(
            id=0,
            group_id=group_id,
            status="NONE",
            items=[],
            subtotal_paise=0,
            total_paise=0,
            item_count=0,
            member_contributions=[],
        )

    active_member_ids = {
        gm.user_id for gm in _load_active_group_members(db, group_id)
    }
    items_out: list[CartItemOut] = []
    total_qty = 0
    for item in cart.items:
        line_total = item.unit_price_paise * item.quantity
        total_qty += item.quantity
        current_price = int(item.menu_item.price_paise)
        price_changed = current_price != int(item.unit_price_paise)
        assigned_active = (
            True
            if item.assigned_member_id is None
            else (item.assigned_member_id in active_member_ids)
        )
        items_out.append(
            CartItemOut(
                id=item.id,
                cart_id=item.cart_id,
                menu_item_id=item.menu_item_id,
                menu_item_name=item.menu_item.name,
                restaurant_id=item.menu_item.restaurant_id,
                restaurant_name=item.menu_item.restaurant.name,
                dietary_tags=_parse_json_list(item.menu_item.dietary_tags),
                is_available=item.menu_item.is_available,
                added_by_user_id=item.added_by_user_id,
                added_by_name=item.added_by_user.name,
                assigned_member_id=item.assigned_member_id,
                assigned_member_name=item.assigned_member.name if item.assigned_member else None,
                assigned_member_is_active=assigned_active,
                quantity=item.quantity,
                unit_price_paise=item.unit_price_paise,
                current_menu_price_paise=current_price,
                price_changed=price_changed,
                line_total_paise=line_total,
                notes=item.notes,
            )
        )

    subtotal_paise, contributions = calculate_contributions(db, group_id, list(cart.items))
    return CartOut(
        id=cart.id,
        group_id=group_id,
        status=cart.status,
        items=items_out,
        subtotal_paise=subtotal_paise,
        total_paise=subtotal_paise,
        item_count=total_qty,
        member_contributions=contributions,
    )


@router.get("/{group_id}/cart", response_model=CartOut)
def get_group_cart(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Retrieve the active shared group cart and per-member contributions."""
    group = get_group_or_404(db, group_id)
    require_group_member(db, group_id, current_user.id, active_only=False)
    cart = get_or_create_active_cart(db, group, create_if_missing=(group.status == "ACTIVE"))
    return build_cart_out(db, group_id, cart)


@router.post("/{group_id}/cart/items", response_model=CartOut, status_code=status.HTTP_201_CREATED)
def add_cart_item(
    group_id: int,
    payload: CartItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Add a seeded menu item to the group's shared cart with price snapshot."""
    group = get_group_or_404(db, group_id)
    _require_active_group(group)
    require_group_member(db, group_id, current_user.id, active_only=True)

    menu_item = db.scalars(select(MenuItem).where(MenuItem.id == payload.menu_item_id)).first()
    if menu_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found.")
    if not menu_item.is_available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"'{menu_item.name}' is currently unavailable.",
        )

    if payload.assigned_member_id is not None:
        assigned_member = db.scalars(
            select(GroupMember).where(
                GroupMember.group_id == group_id,
                GroupMember.user_id == payload.assigned_member_id,
                GroupMember.is_active.is_(True),
            )
        ).first()
        if assigned_member is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assigned member must be an active member of this group.",
            )

    cart = get_or_create_active_cart(db, group, create_if_missing=True)
    assert cart is not None

    existing_line = db.scalars(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.menu_item_id == menu_item.id,
            CartItem.added_by_user_id == current_user.id,
            CartItem.assigned_member_id == payload.assigned_member_id,
            CartItem.notes == payload.notes,
            CartItem.unit_price_paise == menu_item.price_paise,
        )
    ).first()

    if existing_line is not None:
        existing_line.quantity += payload.quantity
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                menu_item_id=menu_item.id,
                added_by_user_id=current_user.id,
                quantity=payload.quantity,
                unit_price_paise=menu_item.price_paise,
                assigned_member_id=payload.assigned_member_id,
                notes=payload.notes,
            )
        )

    db.commit()
    db.expire_all()
    refreshed_cart = get_or_create_active_cart(db, group, create_if_missing=False)
    return build_cart_out(db, group_id, refreshed_cart)


@router.patch("/{group_id}/cart/items/{item_id}", response_model=CartOut)
def update_cart_item(
    group_id: int,
    item_id: int,
    payload: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Update quantity, assigned member, or notes for a shared cart item."""
    group = get_group_or_404(db, group_id)
    _require_active_group(group)
    require_group_member(db, group_id, current_user.id, active_only=True)

    cart = get_or_create_active_cart(db, group, create_if_missing=False)
    if cart is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active cart not found.")

    cart_item = db.scalars(
        select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id)
    ).first()
    if cart_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found.")

    if payload.quantity is not None:
        cart_item.quantity = payload.quantity

    if payload.clear_assigned_member:
        cart_item.assigned_member_id = None
    elif payload.assigned_member_id is not None:
        assigned_member = db.scalars(
            select(GroupMember).where(
                GroupMember.group_id == group_id,
                GroupMember.user_id == payload.assigned_member_id,
                GroupMember.is_active.is_(True),
            )
        ).first()
        if assigned_member is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assigned member must be an active member of this group.",
            )
        cart_item.assigned_member_id = payload.assigned_member_id

    if payload.notes is not None:
        cart_item.notes = payload.notes

    db.commit()
    db.expire_all()
    refreshed_cart = get_or_create_active_cart(db, group, create_if_missing=False)
    return build_cart_out(db, group_id, refreshed_cart)


@router.delete("/{group_id}/cart/items/{item_id}", response_model=CartOut)
def remove_cart_item(
    group_id: int,
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Remove an item from the active shared group cart."""
    group = get_group_or_404(db, group_id)
    _require_active_group(group)
    require_group_member(db, group_id, current_user.id, active_only=True)

    cart = get_or_create_active_cart(db, group, create_if_missing=False)
    if cart is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active cart not found.")

    cart_item = db.scalars(
        select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id)
    ).first()
    if cart_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found.")

    db.delete(cart_item)
    db.commit()
    db.expire_all()
    refreshed_cart = get_or_create_active_cart(db, group, create_if_missing=False)
    return build_cart_out(db, group_id, refreshed_cart)


@router.post("/{group_id}/cart/sync-prices", response_model=CartOut)
def sync_cart_prices(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    """Refresh stale cart snapshot prices to match the current MenuItem prices."""
    group = get_group_or_404(db, group_id)
    _require_active_group(group)
    require_group_member(db, group_id, current_user.id, active_only=True)

    cart = get_or_create_active_cart(db, group, create_if_missing=False)
    if cart is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active cart not found.")

    updated = False
    for ci in cart.items:
        current_price = int(ci.menu_item.price_paise)
        if int(ci.unit_price_paise) != current_price:
            ci.unit_price_paise = current_price
            updated = True

    if updated:
        db.commit()
        db.expire_all()
        cart = get_or_create_active_cart(db, group, create_if_missing=False)
    return build_cart_out(db, group_id, cart)


@router.get("/{group_id}/cart/split", response_model=CartSplitOut)
def get_cart_split(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartSplitOut:
    """Return backend-calculated per-member contributions for the active shared cart."""
    group = get_group_or_404(db, group_id)
    require_group_member(db, group_id, current_user.id, active_only=False)
    cart = get_or_create_active_cart(db, group, create_if_missing=False)
    if cart is None:
        return CartSplitOut(
            group_id=group_id,
            cart_id=0,
            subtotal_paise=0,
            total_paise=0,
            active_member_count=0,
            split_method="ITEM_BASED",
            member_contributions=[],
        )

    subtotal_paise, contributions = calculate_contributions(db, group_id, list(cart.items))
    return CartSplitOut(
        group_id=group_id,
        cart_id=cart.id,
        subtotal_paise=subtotal_paise,
        total_paise=subtotal_paise,
        active_member_count=len(contributions),
        split_method="ITEM_BASED",
        member_contributions=contributions,
    )
