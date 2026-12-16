"""Automated Stage 1 backend tests using an isolated temporary SQLite test database."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.seed import seed_database


@pytest.fixture()
def test_env(tmp_path: Path):
    """Create a fresh isolated SQLite test database and override FastAPI's get_db."""
    db_file = tmp_path / "test_campus.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(test_engine, "connect")
    def _enable_fk(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)

    with TestingSessionLocal() as db:
        seed_database(db)

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            yield client, test_engine, TestingSessionLocal
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()


def _login_headers(client: TestClient, username: str) -> tuple[dict[str, str], int]:
    resp = client.post("/api/v1/auth/demo-login", json={"username": username})
    assert resp.status_code == 200
    data = resp.json()
    assert data["is_demo"] is True
    user_id = data["user"]["id"]
    return {"X-Demo-User-Id": str(user_id)}, user_id


def test_database_initialization_and_repeatable_seed(test_env):
    client, test_engine, TestingSessionLocal = test_env
    tables = set(inspect(test_engine).get_table_names())
    expected_tables = {
        "users",
        "student_profiles",
        "food_preferences",
        "groups",
        "group_members",
        "budgets",
        "restaurants",
        "menu_items",
        "carts",
        "cart_items",
        "orders",
        "order_members",
        "spending_records",
        "group_preferences",
        "group_food_memory",
        "pickup_points",
    }
    assert expected_tables.issubset(tables)

    with test_engine.connect() as conn:
        assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1

    with TestingSessionLocal() as db:
        second_seed = seed_database(db)
        assert second_seed == {"users": 0, "restaurants": 0, "menu_items": 0, "pickup_points": 0}

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"


def test_demo_login_profile_and_preferences_update(test_env):
    client, _, _ = test_env
    headers, _ = _login_headers(client, "aarav")

    me = client.get("/api/v1/users/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["username"] == "aarav"
    assert "VEG" in me.json()["food_preferences"]["dietary_tags"]

    updated = client.put(
        "/api/v1/users/preferences",
        headers=headers,
        json={
            "cuisine_preferences": ["North Indian", "Healthy"],
            "dietary_tags": ["VEG"],
            "allergy_tags": ["TREE_NUTS"],
            "dislikes": ["Mushrooms", "Olives"],
        },
    )
    assert updated.status_code == 200
    prefs = updated.json()["food_preferences"]
    assert prefs["allergy_tags"] == ["TREE_NUTS"]
    assert "Olives" in prefs["dislikes"]


def test_group_creation_joining_duplicate_and_closed_rules(test_env):
    client, _, _ = test_env
    aarav_h, _ = _login_headers(client, "aarav")
    diya_h, _ = _login_headers(client, "diya")

    # Create temporary group
    temp_resp = client.post(
        "/api/v1/groups",
        headers=aarav_h,
        json={"name": "Exam Night Snacks", "group_type": "TEMPORARY"},
    )
    assert temp_resp.status_code == 201
    temp_group = temp_resp.json()
    assert temp_group["group_type"] == "TEMPORARY"
    assert temp_group["status"] == "ACTIVE"
    join_code = temp_group["join_code"]

    # Join as Diya
    join_resp = client.post(
        "/api/v1/groups/join",
        headers=diya_h,
        json={"join_code": join_code},
    )
    assert join_resp.status_code == 200
    assert len(join_resp.json()["members"]) == 2

    # Duplicate active membership must be rejected
    dup_resp = client.post(
        "/api/v1/groups/join",
        headers=diya_h,
        json={"join_code": join_code},
    )
    assert dup_resp.status_code == 409

    # Close temporary group
    close_resp = client.post(f"/api/v1/groups/{temp_group['id']}/close", headers=aarav_h)
    assert close_resp.status_code == 200
    assert close_resp.json()["status"] == "CLOSED"

    # Closed group cannot accept new members
    rohan_h, _ = _login_headers(client, "rohan")
    closed_join = client.post(
        "/api/v1/groups/join",
        headers=rohan_h,
        json={"join_code": join_code},
    )
    assert closed_join.status_code == 400


def test_permanent_group_cannot_close_and_recommendation_eligibility_contract(test_env):
    client, _, _ = test_env
    aarav_h, _ = _login_headers(client, "aarav")

    perm_resp = client.post(
        "/api/v1/groups",
        headers=aarav_h,
        json={"name": "Hostel H4 Regulars", "group_type": "PERMANENT"},
    )
    assert perm_resp.status_code == 201
    perm_group = perm_resp.json()
    assert perm_group["recommendation_eligible"] is False

    # Permanent group cannot be closed
    close_perm = client.post(f"/api/v1/groups/{perm_group['id']}/close", headers=aarav_h)
    assert close_perm.status_code == 400

    # Zero completed orders -> NOT_ENOUGH_HISTORY
    rec_resp = client.post(f"/api/v1/groups/{perm_group['id']}/recommendations", headers=aarav_h)
    assert rec_resp.status_code == 200
    assert rec_resp.json()["status"] == "NOT_ENOUGH_HISTORY"
    assert rec_resp.json()["memory_used"] is False
    assert rec_resp.json()["recommendations"] == []

    # Food memory returns EMPTY state for permanent group with 0 completed orders
    mem_resp = client.get(f"/api/v1/groups/{perm_group['id']}/food-memory", headers=aarav_h)
    assert mem_resp.status_code == 200
    assert mem_resp.json()["status"] == "EMPTY"
    assert mem_resp.json()["memory_available"] is False


def test_cart_splits_budget_preview_empty_rejection_and_checkout_history(test_env):
    client, _, _ = test_env
    aarav_h, aarav_id = _login_headers(client, "aarav")
    rohan_h, rohan_id = _login_headers(client, "rohan")

    # Create permanent group with ₹300 (30000 paise) budget
    g = client.post(
        "/api/v1/groups",
        headers=aarav_h,
        json={"name": "CSE Lunch Club", "group_type": "PERMANENT", "budget_paise": 30000},
    ).json()
    gid = g["id"]

    # Rohan joins
    client.post("/api/v1/groups/join", headers=rohan_h, json={"join_code": g["join_code"]})

    # Pickup points & restaurants
    pts = client.get("/api/v1/pickup-points").json()
    assert len(pts) >= 1
    pickup_id = pts[0]["id"]

    # Empty cart checkout must be rejected
    empty_preview = client.post(
        f"/api/v1/groups/{gid}/orders/preview",
        headers=aarav_h,
        json={"pickup_point_id": pickup_id},
    )
    assert empty_preview.status_code == 200
    assert empty_preview.json()["can_checkout"] is False

    empty_order = client.post(
        f"/api/v1/groups/{gid}/orders",
        headers=aarav_h,
        json={"pickup_point_id": pickup_id, "confirm_simulated_checkout": True},
    )
    assert empty_order.status_code == 400

    # Fetch restaurant menu
    rests = client.get("/api/v1/restaurants").json()
    menu = client.get(f"/api/v1/restaurants/{rests[0]['id']}/menu").json()
    veg_item = next(m for m in menu if "VEG" in m["dietary_tags"])
    nonveg_item = next(m for m in menu if "NON_VEG" in m["dietary_tags"])

    # Aarav adds veg_item; Rohan adds nonveg_item assigned to Rohan
    cart1 = client.post(
        f"/api/v1/groups/{gid}/cart/items",
        headers=aarav_h,
        json={"menu_item_id": veg_item["id"], "quantity": 1},
    )
    assert cart1.status_code == 201

    cart2 = client.post(
        f"/api/v1/groups/{gid}/cart/items",
        headers=rohan_h,
        json={"menu_item_id": nonveg_item["id"], "quantity": 2, "assigned_member_id": rohan_id},
    )
    assert cart2.status_code == 201
    rohan_line = next(i for i in cart2.json()["items"] if i["menu_item_id"] == nonveg_item["id"])

    # Update quantity of Rohan's item to 1
    patched = client.patch(
        f"/api/v1/groups/{gid}/cart/items/{rohan_line['id']}",
        headers=rohan_h,
        json={"quantity": 1},
    )
    assert patched.status_code == 200

    # Verify individual contribution split
    split = client.get(f"/api/v1/groups/{gid}/cart/split", headers=aarav_h).json()
    expected_total = veg_item["price_paise"] + nonveg_item["price_paise"]
    assert split["total_paise"] == expected_total
    contribs = {c["user_id"]: c for c in split["member_contributions"]}
    assert contribs[aarav_id]["item_based_paise"] == veg_item["price_paise"]
    assert contribs[rohan_id]["item_based_paise"] == nonveg_item["price_paise"]
    assert sum(c["equal_split_paise"] for c in split["member_contributions"]) == expected_total

    # Budget check (projected total = 31000 paise > 30000 paise -> warning!)
    bud_before = client.get(f"/api/v1/groups/{gid}/budget", headers=aarav_h).json()
    assert bud_before["active_cart_paise"] == expected_total
    if expected_total > 30000:
        assert len(bud_before["warnings"]) >= 1

    # Simulated checkout
    order_resp = client.post(
        f"/api/v1/groups/{gid}/orders",
        headers=aarav_h,
        json={"pickup_point_id": pickup_id, "confirm_simulated_checkout": True},
    )
    assert order_resp.status_code == 201
    order = order_resp.json()
    assert order["status"] == "COMPLETED"
    assert order["is_simulated"] is True
    assert order["total_paise"] == expected_total

    # Order appears in history and budget completed spend updates
    hist = client.get(f"/api/v1/groups/{gid}/history", headers=aarav_h).json()
    assert len(hist) == 1
    assert hist[0]["id"] == order["id"]

    bud_after = client.get(f"/api/v1/groups/{gid}/budget", headers=aarav_h).json()
    assert bud_after["completed_spent_paise"] == expected_total
    assert bud_after["active_cart_paise"] == 0
    assert bud_after["remaining_after_completed_paise"] == 30000 - expected_total


def test_assigned_allergy_conflict_blocks_checkout(test_env):
    client, _, _ = test_env
    diya_h, diya_id = _login_headers(client, "diya")  # Diya has PEANUTS allergy

    g = client.post(
        "/api/v1/groups",
        headers=diya_h,
        json={"name": "Study Snack", "group_type": "TEMPORARY"},
    ).json()
    gid = g["id"]

    pts = client.get("/api/v1/pickup-points").json()
    rests = client.get("/api/v1/restaurants").json()
    peanut_item = None
    for r in rests:
        menu = client.get(f"/api/v1/restaurants/{r['id']}/menu").json()
        for m in menu:
            if "CONTAINS_PEANUTS" in m["dietary_tags"]:
                peanut_item = m
                break
        if peanut_item:
            break
    assert peanut_item is not None

    client.post(
        f"/api/v1/groups/{gid}/cart/items",
        headers=diya_h,
        json={"menu_item_id": peanut_item["id"], "quantity": 1, "assigned_member_id": diya_id},
    )

    preview = client.post(
        f"/api/v1/groups/{gid}/orders/preview",
        headers=diya_h,
        json={"pickup_point_id": pts[0]["id"]},
    ).json()
    assert preview["can_checkout"] is False
    assert any(w["severity"] == "BLOCKING" for w in preview["dietary_warnings"])
