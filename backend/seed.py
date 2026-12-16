"""Idempotent seed script for Swiggy Campus Collective demo data.

Run from project root:
    python -m backend.seed
"""

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import SessionLocal, init_db
from backend.models import (
    FoodPreference,
    MenuItem,
    PickupPoint,
    Restaurant,
    StudentProfile,
    User,
)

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


def run_seed() -> None:
    """Initialize tables and run idempotent seeding."""
    init_db()
    with SessionLocal() as db:
        counts = seed_database(db)
        print(f"Seed complete (newly created): {counts}")


if __name__ == "__main__":
    run_seed()
