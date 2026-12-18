"""Idempotent seed & reset CLI for Swiggy Campus Collective demo data.

Run from project root (does NOT run automatically on app startup):
    python -m backend.seed                     # Catalog + 5 demo users (idempotent)
    python -m backend.seed --with-demo-groups  # Also seed 3 showcase groups (idempotent)
    python -m backend.seed --reset             # Wipe DB & reseed catalog + users + 3 showcase groups
    python -m backend.seed --reset --catalog-only  # Wipe DB & reseed catalog + users only
"""

import argparse
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from backend.database import Base, SessionLocal, engine, init_db
from backend.food_memory import rebuild_group_food_memory
from backend.models import (
    Budget,
    Cart,
    CartItem,
    FoodPreference,
    Group,
    GroupMember,
    MenuItem,
    Order,
    OrderMember,
    PickupPoint,
    Restaurant,
    SpendingRecord,
    StudentProfile,
    User,
)
from backend.rewards import sync_group_rewards

DEMO_USERS = [
    {
        "username": "aarav",
        "name": "Aarav Mehta",
        "email": "aarav.demo@campus.local",
        "campus_name": "North Campus",
        "year_section": "3rd Year CSE-A",
        "display_name": "Aarav (Hostel H4)",
        "cuisine_preferences": ["North Indian", "South Indian"],
        "dietary_tags": ["VEG"],
        "allergy_tags": [],
        "dislikes": ["Mushrooms"],
    },
    {
        "username": "diya",
        "name": "Diya Nair",
        "email": "diya.demo@campus.local",
        "campus_name": "North Campus",
        "year_section": "3rd Year ECE-B",
        "display_name": "Diya (Library Crew)",
        "cuisine_preferences": ["South Indian", "Healthy", "Pan-Asian"],
        "dietary_tags": ["VEG"],
        "allergy_tags": ["PEANUTS"],
        "dislikes": ["Extra Spicy"],
    },
    {
        "username": "rohan",
        "name": "Rohan Verma",
        "email": "rohan.demo@campus.local",
        "campus_name": "North Campus",
        "year_section": "2nd Year ME-A",
        "display_name": "Rohan (Sports Wing)",
        "cuisine_preferences": ["North Indian", "Fast Food", "Pan-Asian"],
        "dietary_tags": ["NON_VEG"],
        "allergy_tags": [],
        "dislikes": ["Bitter Gourd"],
    },
    {
        "username": "meera",
        "name": "Meera Iyer",
        "email": "meera.demo@campus.local",
        "campus_name": "North Campus",
        "year_section": "4th Year Biotech",
        "display_name": "Meera (Bio Lab)",
        "cuisine_preferences": ["South Indian", "Healthy", "Mediterranean"],
        "dietary_tags": ["VEGAN"],
        "allergy_tags": ["DAIRY"],
        "dislikes": ["Heavy Cream"],
    },
    {
        "username": "kabir",
        "name": "Kabir Singh",
        "email": "kabir.demo@campus.local",
        "campus_name": "North Campus",
        "year_section": "3rd Year CSE-B",
        "display_name": "Kabir (Coding Club)",
        "cuisine_preferences": ["Fast Food", "North Indian"],
        "dietary_tags": ["NON_VEG"],
        "allergy_tags": ["SHELLFISH"],
        "dislikes": ["Raisins"],
    },
]

DEMO_RESTAURANTS = [
    {
        "name": "Campus Spice Kitchen",
        "cuisine": "North Indian",
        "description": "[Demo Data] Comfort North Indian thalis, rolls, and curries near Main Gate.",
        "items": [
            {
                "name": "Paneer Butter Masala Bowl",
                "description": "Rich tomato-butter paneer gravy served with jeera rice.",
                "category": "Bowls",
                "price_paise": 16500,
                "dietary_tags": ["VEG", "CONTAINS_DAIRY"],
                "is_available": True,
            },
            {
                "name": "Dal Tadka Rice Combo",
                "description": "Yellow lentil tadka with steamed basmati rice and salad.",
                "category": "Combos",
                "price_paise": 12000,
                "dietary_tags": ["VEG", "VEGAN", "GLUTEN_FREE"],
                "is_available": True,
            },
            {
                "name": "Chicken Tikka Kathi Roll",
                "description": "Char-grilled chicken tikka wrapped in flaky paratha with mint chutney.",
                "category": "Rolls",
                "price_paise": 14500,
                "dietary_tags": ["NON_VEG"],
                "is_available": True,
            },
            {
                "name": "Subz Dum Biryani",
                "description": "Fragrant basmati rice layered with spiced seasonal vegetables.",
                "category": "Biryani",
                "price_paise": 15000,
                "dietary_tags": ["VEG", "VEGAN"],
                "is_available": True,
            },
            {
                "name": "Butter Garlic Naan (2 pcs)",
                "description": "Tandoor-baked flatbread brushed with garlic butter.",
                "category": "Breads",
                "price_paise": 7500,
                "dietary_tags": ["VEG", "CONTAINS_DAIRY"],
                "is_available": True,
            },
        ],
    },
    {
        "name": "Dosa & Co. Express",
        "cuisine": "South Indian",
        "description": "[Demo Data] Crisp dosas, hot idlis, and filter coffee for study breaks.",
        "items": [
            {
                "name": "Classic Masala Dosa",
                "description": "Fermented rice-lentil crepe stuffed with spiced potato masala.",
                "category": "Dosa",
                "price_paise": 9500,
                "dietary_tags": ["VEG", "VEGAN", "GLUTEN_FREE"],
                "is_available": True,
            },
            {
                "name": "Idli Sambar Plate (3 pcs)",
                "description": "Steamed rice cakes served with lentil sambar and coconut chutney.",
                "category": "Breakfast",
                "price_paise": 7000,
                "dietary_tags": ["VEG", "VEGAN", "GLUTEN_FREE"],
                "is_available": True,
            },
            {
                "name": "Ghee Roast Podi Dosa",
                "description": "Crispy dosa roasted with clarified butter and gunpowder podi.",
                "category": "Dosa",
                "price_paise": 11500,
                "dietary_tags": ["VEG", "CONTAINS_DAIRY", "GLUTEN_FREE"],
                "is_available": True,
            },
            {
                "name": "Curd Rice & Pickle Bowl",
                "description": "Cooling tempered yogurt rice with mustard seeds and curry leaves.",
                "category": "Bowls",
                "price_paise": 8500,
                "dietary_tags": ["VEG", "CONTAINS_DAIRY", "GLUTEN_FREE"],
                "is_available": True,
            },
        ],
    },
    {
        "name": "Wok & Bowl Hub",
        "cuisine": "Pan-Asian",
        "description": "[Demo Data] Late-evening noodles, rice bowls, and stir-fries for hostel groups.",
        "items": [
            {
                "name": "Veg Hakka Noodles",
                "description": "Wok-tossed noodles with cabbage, bell peppers, and soy glaze.",
                "category": "Noodles",
                "price_paise": 13000,
                "dietary_tags": ["VEG", "VEGAN"],
                "is_available": True,
            },
            {
                "name": "Kung Pao Tofu (Peanut)",
                "description": "Crispy tofu stir-fried with chilli sauce and roasted peanuts.",
                "category": "Mains",
                "price_paise": 15500,
                "dietary_tags": ["VEG", "VEGAN", "CONTAINS_PEANUTS"],
                "is_available": True,
            },
            {
                "name": "Chilli Chicken Fried Rice",
                "description": "Spicy diced chicken paired with garlic egg fried rice.",
                "category": "Bowls",
                "price_paise": 17500,
                "dietary_tags": ["NON_VEG"],
                "is_available": True,
            },
            {
                "name": "Crispy Chilli Baby Corn",
                "description": "Crunchy starter tossed in spring onion and sweet-spicy sauce.",
                "category": "Starters",
                "price_paise": 12500,
                "dietary_tags": ["VEG", "VEGAN"],
                "is_available": True,
            },
        ],
    },
    {
        "name": "Hostel Crust & Wraps",
        "cuisine": "Fast Food",
        "description": "[Demo Data] Quick wraps, burgers, and late-night snacks.",
        "items": [
            {
                "name": "Peri Peri Paneer Wrap",
                "description": "Grilled peri-peri paneer cubes with crunchy slaw in tortilla wrap.",
                "category": "Wraps",
                "price_paise": 13500,
                "dietary_tags": ["VEG", "CONTAINS_DAIRY"],
                "is_available": True,
            },
            {
                "name": "Classic Crispy Chicken Burger",
                "description": "Spiced chicken fillet with lettuce and mayo in a toasted bun.",
                "category": "Burgers",
                "price_paise": 15000,
                "dietary_tags": ["NON_VEG"],
                "is_available": True,
            },
            {
                "name": "Farmhouse Veg Personal Pizza",
                "description": "8-inch hand-tossed crust with mozzarella, peppers, and sweet corn.",
                "category": "Pizza",
                "price_paise": 19500,
                "dietary_tags": ["VEG", "CONTAINS_DAIRY"],
                "is_available": True,
            },
            {
                "name": "Salted Peri Fries",
                "description": "Crisp golden potato fries dusted with campus peri-peri spice.",
                "category": "Sides",
                "price_paise": 8000,
                "dietary_tags": ["VEG", "VEGAN", "GLUTEN_FREE"],
                "is_available": True,
            },
        ],
    },
    {
        "name": "GreenBowl Collective",
        "cuisine": "Healthy",
        "description": "[Demo Data] High-protein bowls and fresh salads crafted for campus teams.",
        "items": [
            {
                "name": "Mediterranean Falafel Bowl",
                "description": "Herb falafel, hummus, cucumber-tomato salad, and pita.",
                "category": "Bowls",
                "price_paise": 16000,
                "dietary_tags": ["VEG", "VEGAN"],
                "is_available": True,
            },
            {
                "name": "Grilled Chicken Quinoa Bowl",
                "description": "Herb-marinated chicken breast with quinoa and roasted veggies.",
                "category": "Bowls",
                "price_paise": 19000,
                "dietary_tags": ["NON_VEG", "GLUTEN_FREE"],
                "is_available": True,
            },
            {
                "name": "Peanut Sesame Crunch Salad",
                "description": "Shredded greens, edamame, and sesame-peanut dressing.",
                "category": "Salads",
                "price_paise": 14000,
                "dietary_tags": ["VEG", "VEGAN", "CONTAINS_PEANUTS"],
                "is_available": True,
            },
        ],
    },
]

DEMO_PICKUP_POINTS = [
    {
        "name": "Main Academic Block Gate",
        "description": "Near the security desk and cycle stand outside Lecture Hall 1.",
    },
    {
        "name": "North Hostel Courtyard",
        "description": "Drop-off bench outside Hostel H3/H4 common gate.",
    },
    {
        "name": "Central Library Steps",
        "description": "Shaded seating area right below the main library entrance.",
    },
    {
        "name": "Student Activity Centre (SAC)",
        "description": "Beside the auditorium plaza and club rooms.",
    },
]


def seed_database(db: Session) -> dict[str, int]:
    """Insert demo users, restaurants, menu items, and pickup points idempotently."""
    created_counts = {"users": 0, "restaurants": 0, "menu_items": 0, "pickup_points": 0}

    for user_data in DEMO_USERS:
        existing_user = db.scalars(
            select(User).where(User.username == user_data["username"])
        ).first()
        if existing_user is None:
            user = User(
                username=user_data["username"],
                name=user_data["name"],
                email=user_data["email"],
            )
            db.add(user)
            db.flush()

            db.add(
                StudentProfile(
                    user_id=user.id,
                    campus_name=user_data["campus_name"],
                    year_section=user_data["year_section"],
                    display_name=user_data["display_name"],
                )
            )
            db.add(
                FoodPreference(
                    user_id=user.id,
                    cuisine_preferences=json.dumps(user_data["cuisine_preferences"]),
                    dietary_tags=json.dumps(user_data["dietary_tags"]),
                    allergy_tags=json.dumps(user_data["allergy_tags"]),
                    dislikes=json.dumps(user_data["dislikes"]),
                )
            )
            created_counts["users"] += 1

    for rest_data in DEMO_RESTAURANTS:
        restaurant = db.scalars(
            select(Restaurant).where(Restaurant.name == rest_data["name"])
        ).first()
        if restaurant is None:
            restaurant = Restaurant(
                name=rest_data["name"],
                cuisine=rest_data["cuisine"],
                description=rest_data["description"],
                is_demo_data=True,
            )
            db.add(restaurant)
            db.flush()
            created_counts["restaurants"] += 1

        for item_data in rest_data["items"]:
            existing_item = db.scalars(
                select(MenuItem).where(
                    MenuItem.restaurant_id == restaurant.id,
                    MenuItem.name == item_data["name"],
                )
            ).first()
            if existing_item is None:
                db.add(
                    MenuItem(
                        restaurant_id=restaurant.id,
                        name=item_data["name"],
                        description=item_data["description"],
                        category=item_data["category"],
                        price_paise=item_data["price_paise"],
                        dietary_tags=json.dumps(item_data["dietary_tags"]),
                        is_available=item_data["is_available"],
                    )
                )
                created_counts["menu_items"] += 1

    for point_data in DEMO_PICKUP_POINTS:
        existing_point = db.scalars(
            select(PickupPoint).where(PickupPoint.name == point_data["name"])
        ).first()
        if existing_point is None:
            db.add(
                PickupPoint(
                    name=point_data["name"],
                    description=point_data["description"],
                    is_active=True,
                )
            )
            created_counts["pickup_points"] += 1

    db.commit()
    return created_counts


def _seed_historical_order(
    db: Session,
    group: Group,
    placed_by: User,
    pickup_point: PickupPoint,
    item_assignments: list[tuple[MenuItem, User, int]],
    completed_at: datetime,
) -> Order:
    """Create a realistic completed simulated order with cart, splits, and spending records."""
    cart = Cart(group_id=group.id, status="CHECKED_OUT", created_at=completed_at, updated_at=completed_at)
    db.add(cart)
    db.flush()

    subtotal = 0
    per_user_total: dict[int, int] = {}
    per_user_items: dict[int, list[str]] = {}

    for menu_item, user, qty in item_assignments:
        price = int(menu_item.price_paise)
        line_total = price * qty
        subtotal += line_total
        db.add(
            CartItem(
                cart_id=cart.id,
                menu_item_id=menu_item.id,
                added_by_user_id=user.id,
                assigned_member_id=user.id,
                quantity=qty,
                unit_price_paise=price,
                created_at=completed_at,
            )
        )
        per_user_total[user.id] = per_user_total.get(user.id, 0) + line_total
        per_user_items.setdefault(user.id, []).append(f"{qty}x {menu_item.name}")

    order = Order(
        group_id=group.id,
        cart_id=cart.id,
        placed_by_user_id=placed_by.id,
        status="COMPLETED",
        subtotal_paise=subtotal,
        total_paise=subtotal,
        pickup_point_id=pickup_point.id,
        is_simulated=True,
        created_at=completed_at,
        completed_at=completed_at,
    )
    db.add(order)
    db.flush()

    for user_id, amount in per_user_total.items():
        db.add(
            OrderMember(
                order_id=order.id,
                user_id=user_id,
                contribution_paise=amount,
                item_summary_json=json.dumps(per_user_items.get(user_id, [])),
            )
        )
        db.add(
            SpendingRecord(
                group_id=group.id,
                order_id=order.id,
                user_id=user_id,
                amount_paise=amount,
                created_at=completed_at,
            )
        )

    db.flush()
    return order


def seed_demo_groups(db: Session) -> dict[str, int]:
    """Idempotently seed 3 showcase demo groups for immediate Stage 3 walkthroughs:

    1. H4CREW (PERMANENT with 3 completed orders) -> Food Memory, 2nd-order recs, budget & rewards.
    2. CSE1ST (PERMANENT with 0 completed orders) -> Manual 1st-order NOT_ENOUGH_HISTORY rule.
    3. LIBTMP (ACTIVE TEMPORARY) -> Current-member-only recs, no persistent memory.
    """
    counts = {"groups": 0, "orders": 0}

    users = {u.username: u for u in db.scalars(select(User)).all()}
    items = {mi.name: mi for mi in db.scalars(select(MenuItem)).all()}
    pickup_points = {pt.name: pt for pt in db.scalars(select(PickupPoint)).all()}

    required_users = ("aarav", "diya", "rohan", "meera", "kabir")
    if not all(u in users for u in required_users) or not pickup_points:
        return counts

    def _pickup(name: str) -> PickupPoint:
        return pickup_points.get(name) or next(iter(pickup_points.values()))

    # 1. PERMANENT group WITH completed order history
    h4 = db.scalars(select(Group).where(Group.join_code == "H4CREW")).first()
    if h4 is None:
        h4 = Group(
            name="Hostel H4 Dinner Crew",
            group_type="PERMANENT",
            join_code="H4CREW",
            created_by=users["aarav"].id,
            status="ACTIVE",
        )
        db.add(h4)
        db.flush()
        counts["groups"] += 1

        db.add_all(
            [
                GroupMember(group_id=h4.id, user_id=users["aarav"].id, role="ADMIN", is_active=True),
                GroupMember(group_id=h4.id, user_id=users["diya"].id, role="MEMBER", is_active=True),
                GroupMember(group_id=h4.id, user_id=users["rohan"].id, role="MEMBER", is_active=True),
                Budget(scope_type="GROUP", scope_id=h4.id, amount_paise=120000, period="WEEKLY"),
            ]
        )
        db.flush()

        now = datetime.now(timezone.utc)
        order_specs = [
            (
                now - timedelta(days=4, hours=2),
                _pickup("North Hostel Courtyard"),
                [
                    (items["Classic Masala Dosa"], users["aarav"], 1),
                    (items["Idli Sambar Plate (3 pcs)"], users["diya"], 1),
                    (items["Dal Tadka Rice Combo"], users["rohan"], 1),
                ],
            ),
            (
                now - timedelta(days=2, hours=5),
                _pickup("Central Library Steps"),
                [
                    (items["Veg Hakka Noodles"], users["aarav"], 1),
                    (items["Crispy Chilli Baby Corn"], users["diya"], 1),
                    (items["Chilli Chicken Fried Rice"], users["rohan"], 1),
                ],
            ),
            (
                now - timedelta(days=1, hours=1),
                _pickup("North Hostel Courtyard"),
                [
                    (items["Classic Masala Dosa"], users["aarav"], 1),
                    (items["Mediterranean Falafel Bowl"], users["diya"], 1),
                    (items["Dal Tadka Rice Combo"], users["rohan"], 1),
                ],
            ),
        ]
        for ts, pt, lines in order_specs:
            if all(mi is not None for mi, _, _ in lines):
                _seed_historical_order(db, h4, users["aarav"], pt, lines, ts)
                counts["orders"] += 1

        db.add(Cart(group_id=h4.id, status="ACTIVE"))
        db.flush()
        rebuild_group_food_memory(db, h4.id)
        sync_group_rewards(db, h4.id, commit=False)

    # 2. PERMANENT group WITHOUT completed history (demonstrates manual 1st order rule)
    cse = db.scalars(select(Group).where(Group.join_code == "CSE1ST")).first()
    if cse is None:
        cse = Group(
            name="CSE Freshers Lunch Club",
            group_type="PERMANENT",
            join_code="CSE1ST",
            created_by=users["aarav"].id,
            status="ACTIVE",
        )
        db.add(cse)
        db.flush()
        counts["groups"] += 1

        db.add_all(
            [
                GroupMember(group_id=cse.id, user_id=users["aarav"].id, role="ADMIN", is_active=True),
                GroupMember(group_id=cse.id, user_id=users["meera"].id, role="MEMBER", is_active=True),
                Budget(scope_type="GROUP", scope_id=cse.id, amount_paise=50000, period="WEEKLY"),
                Cart(group_id=cse.id, status="ACTIVE"),
            ]
        )
        db.flush()

    # 3. ACTIVE TEMPORARY group (demonstrates current-member-only recs & no persistent memory)
    tmp_group = db.scalars(select(Group).where(Group.join_code == "LIBTMP")).first()
    if tmp_group is None:
        tmp_group = Group(
            name="Library Exam Night Crew",
            group_type="TEMPORARY",
            join_code="LIBTMP",
            created_by=users["diya"].id,
            status="ACTIVE",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=12),
        )
        db.add(tmp_group)
        db.flush()
        counts["groups"] += 1

        db.add_all(
            [
                GroupMember(group_id=tmp_group.id, user_id=users["diya"].id, role="ADMIN", is_active=True),
                GroupMember(group_id=tmp_group.id, user_id=users["kabir"].id, role="MEMBER", is_active=True),
                GroupMember(group_id=tmp_group.id, user_id=users["meera"].id, role="MEMBER", is_active=True),
                Budget(scope_type="GROUP", scope_id=tmp_group.id, amount_paise=45000, period="ORDER"),
                Cart(group_id=tmp_group.id, status="ACTIVE"),
            ]
        )
        db.flush()

    db.commit()
    return counts


def reset_database(
    target_engine: Engine | None = None,
    with_demo_groups: bool = True,
) -> dict[str, int]:
    """Drop and recreate all tables, then reseed demo data cleanly."""
    from backend import models  # noqa: F401

    eng = target_engine or engine
    Base.metadata.drop_all(bind=eng)
    Base.metadata.create_all(bind=eng)

    session_factory = SessionLocal if target_engine is None else Session
    if target_engine is None:
        with session_factory() as db:
            counts = seed_database(db)
            if with_demo_groups:
                counts.update(seed_demo_groups(db))
            return counts
    with Session(eng) as db:
        counts = seed_database(db)
        if with_demo_groups:
            counts.update(seed_demo_groups(db))
        return counts


def run_seed(reset: bool = False, with_demo_groups: bool = False) -> None:
    """Initialize tables and run idempotent seeding (or explicit reset)."""
    if reset:
        counts = reset_database(with_demo_groups=with_demo_groups)
        print(f"Database reset & seed complete: {counts}")
        return

    init_db()
    with SessionLocal() as db:
        counts = seed_database(db)
        if with_demo_groups:
            counts.update(seed_demo_groups(db))
        print(f"Seed complete (newly created): {counts}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed or reset Swiggy Campus Collective demo data.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate all tables before seeding (destructive; explicit CLI only).",
    )
    parser.add_argument(
        "--with-demo-groups",
        action="store_true",
        help="Also seed 3 showcase demo groups (H4CREW, CSE1ST, LIBTMP).",
    )
    parser.add_argument(
        "--catalog-only",
        action="store_true",
        help="When used with --reset, seed only users, restaurants, menus, and pickup points.",
    )
    args = parser.parse_args()
    include_groups = (args.reset and not args.catalog_only) or args.with_demo_groups
    run_seed(reset=args.reset, with_demo_groups=include_groups)
