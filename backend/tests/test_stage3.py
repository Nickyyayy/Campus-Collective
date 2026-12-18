"""Automated Stage 3 backend tests covering collective rewards, persistence,
reset/reseed repeatability, edge-case hardening, and full E2E API journeys.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.models import Group, GroupMember, GroupPreference, MenuItem, Order
from backend.rewards import REWARDS_PREF_KEY
from backend.seed import reset_database, seed_database, seed_demo_groups


@pytest.fixture()
def test_env(tmp_path: Path):
    """Create a fresh isolated SQLite test database and override FastAPI's get_db."""
    db_file = tmp_path / "test_stage3.db"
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
    uid = resp.json()["user"]["id"]
    return {"X-Demo-User-Id": str(uid)}, uid


def _find_item(client: TestClient, name_substr: str) -> dict:
    for r in client.get("/api/v1/restaurants").json():
        for m in client.get(f"/api/v1/restaurants/{r['id']}/menu").json():
            if name_substr.lower() in m["name"].lower():
                return m
    raise AssertionError(f"Seeded item matching '{name_substr}' not found")


def _place_order(client: TestClient, headers: dict[str, str], gid: int, item_id: int, pickup_id: int, qty: int = 1, assigned_id: int | None = None):
    payload: dict = {"menu_item_id": item_id, "quantity": qty}
    if assigned_id is not None:
        payload["assigned_member_id"] = assigned_id
    r_add = client.post(f"/api/v1/groups/{gid}/cart/items", headers=headers, json=payload)
    assert r_add.status_code == 201
    r_ord = client.post(
        f"/api/v1/groups/{gid}/orders",
        headers=headers,
        json={"pickup_point_id": pickup_id, "confirm_simulated_checkout": True},
    )
    assert r_ord.status_code == 201
    return r_ord.json()


def test_rewards_progression_persistence_and_no_duplicates(test_env):
    client, _, TestingSessionLocal = test_env
    aarav_h, aarav_id = _login_headers(client, "aarav")
    diya_h, diya_id = _login_headers(client, "diya")
    pts = client.get("/api/v1/pickup-points").json()
    pickup_id = pts[0]["id"]
    idli = _find_item(client, "Idli Sambar")  # ₹70, VEG/VEGAN/GF
    dosa = _find_item(client, "Classic Masala Dosa")  # ₹95, VEG/VEGAN/GF

    g = client.post(
        "/api/v1/groups",
        headers=aarav_h,
        json={"name": "Rewards Squad", "group_type": "PERMANENT", "budget_paise": 20000, "budget_period": "WEEKLY"},
    ).json()
    gid = g["id"]
    client.post("/api/v1/groups/join", headers=diya_h, json={"join_code": g["join_code"]})

    # 0 orders -> all locked
    r0 = client.get(f"/api/v1/groups/{gid}/rewards", headers=aarav_h).json()
    assert r0["status"] == "READY"
    assert r0["is_simulated"] is True
    assert r0["achieved_count"] == 0
    assert r0["total_points"] == 0
    assert all(m["status"] == "LOCKED" for m in r0["milestones"])

    # Insert CANCELLED & PENDING orders -> must NOT unlock any milestones
    cart = client.get(f"/api/v1/groups/{gid}/cart", headers=aarav_h).json()
    with TestingSessionLocal() as db:
        for st in ("CANCELLED", "PENDING"):
            db.add(
                Order(
                    group_id=gid,
                    cart_id=cart["id"],
                    placed_by_user_id=aarav_id,
                    status=st,
                    subtotal_paise=7000,
                    total_paise=7000,
                    pickup_point_id=pickup_id,
                    is_simulated=True,
                    created_at=datetime.now(timezone.utc),
                    completed_at=None,
                )
            )
        db.commit()

    r_after_ignored = client.get(f"/api/v1/groups/{gid}/rewards", headers=aarav_h).json()
    assert r_after_ignored["completed_order_count"] == 0
    assert r_after_ignored["achieved_count"] == 0

    # Order 1: 2 participating members, total ₹165 <= ₹200 weekly budget
    client.post(f"/api/v1/groups/{gid}/cart/items", headers=aarav_h, json={"menu_item_id": idli["id"], "quantity": 1, "assigned_member_id": aarav_id})
    client.post(f"/api/v1/groups/{gid}/cart/items", headers=diya_h, json={"menu_item_id": dosa["id"], "quantity": 1, "assigned_member_id": diya_id})
    ord1 = client.post(
        f"/api/v1/groups/{gid}/orders",
        headers=aarav_h,
        json={"pickup_point_id": pickup_id, "confirm_simulated_checkout": True},
    )
    assert ord1.status_code == 201

    r1 = client.get(f"/api/v1/groups/{gid}/rewards", headers=aarav_h).json()
    by_id1 = {m["id"]: m for m in r1["milestones"]}
    assert by_id1["FIRST_COLLECTIVE_ORDER"]["status"] == "ACHIEVED"
    assert by_id1["WITHIN_GROUP_BUDGET"]["status"] == "ACHIEVED"
    assert by_id1["MULTI_MEMBER_SQUAD"]["status"] == "ACHIEVED"
    assert by_id1["THREE_COMPLETED_ORDERS"]["status"] == "IN_PROGRESS"
    assert by_id1["THREE_COMPLETED_ORDERS"]["current_value"] == 1
    assert by_id1["FIVE_COMPLETED_ORDERS"]["status"] == "IN_PROGRESS"
    first_achieved_ts = by_id1["FIRST_COLLECTIVE_ORDER"]["achieved_at"]
    assert first_achieved_ts is not None

    # Repeat GET must not duplicate or overwrite achieved_at
    r1_repeat = client.get(f"/api/v1/groups/{gid}/rewards", headers=aarav_h).json()
    by_id1_repeat = {m["id"]: m for m in r1_repeat["milestones"]}
    assert by_id1_repeat["FIRST_COLLECTIVE_ORDER"]["achieved_at"] == first_achieved_ts
    assert r1_repeat["achieved_count"] == r1["achieved_count"]

    # Orders 2..5 (exceeding weekly budget) -> WITHIN_GROUP_BUDGET stays achieved, 3 & 5 unlock!
    _place_order(client, aarav_h, gid, idli["id"], pickup_id)
    _place_order(client, aarav_h, gid, idli["id"], pickup_id)
    r3 = client.get(f"/api/v1/groups/{gid}/rewards", headers=aarav_h).json()
    by_id3 = {m["id"]: m for m in r3["milestones"]}
    assert by_id3["THREE_COMPLETED_ORDERS"]["status"] == "ACHIEVED"
    assert by_id3["WITHIN_GROUP_BUDGET"]["status"] == "ACHIEVED"

    _place_order(client, aarav_h, gid, idli["id"], pickup_id)
    _place_order(client, aarav_h, gid, idli["id"], pickup_id)
    r5 = client.get(f"/api/v1/groups/{gid}/rewards", headers=aarav_h).json()
    assert r5["achieved_count"] == r5["total_milestones"] == 5
    assert r5["total_points"] == 500
    assert {m["id"]: m for m in r5["milestones"]}["FIRST_COLLECTIVE_ORDER"]["achieved_at"] == first_achieved_ts

    # Verify persistence row in group_preferences (single row per group)
    with TestingSessionLocal() as db:
        rows = db.scalars(
            select(GroupPreference).where(
                GroupPreference.group_id == gid,
                GroupPreference.preference_key == REWARDS_PREF_KEY,
            )
        ).all()
        assert len(rows) == 1


def test_reset_and_reseed_showcase_demo_groups_repeatable(test_env):
    client, test_engine, TestingSessionLocal = test_env

    counts = reset_database(target_engine=test_engine, with_demo_groups=True)
    assert counts["users"] == 5
    assert counts["restaurants"] == 5
    assert counts["menu_items"] == 20
    assert counts["pickup_points"] == 4
    assert counts["groups"] == 3
    assert counts["orders"] == 3

    # Running seed_database + seed_demo_groups again must be idempotent (0 new rows)
    with TestingSessionLocal() as db:
        assert seed_database(db) == {"users": 0, "restaurants": 0, "menu_items": 0, "pickup_points": 0}
        assert seed_demo_groups(db) == {"groups": 0, "orders": 0}

    aarav_h, _ = _login_headers(client, "aarav")
    diya_h, _ = _login_headers(client, "diya")
    groups = {g["join_code"]: g for g in client.get("/api/v1/groups", headers=aarav_h).json()}
    assert "H4CREW" in groups
    assert "CSE1ST" in groups

    # H4CREW: PERMANENT with 3 completed orders -> memory READY, rewards unlocked
    h4_id = groups["H4CREW"]["id"]
    mem = client.get(f"/api/v1/groups/{h4_id}/food-memory", headers=aarav_h).json()
    assert mem["status"] == "READY"
    assert mem["completed_order_count"] == 3
    rew = client.get(f"/api/v1/groups/{h4_id}/rewards", headers=aarav_h).json()
    assert rew["achieved_count"] == 4  # First, 3 Orders, Budget, Shared Table

    # CSE1ST: PERMANENT with 0 completed orders -> manual first order rule
    cse_id = groups["CSE1ST"]["id"]
    rec_cse = client.post(f"/api/v1/groups/{cse_id}/recommendations", headers=aarav_h).json()
    assert rec_cse["status"] == "NOT_ENOUGH_HISTORY"

    # LIBTMP: ACTIVE TEMPORARY -> recs work immediately, no memory
    diya_groups = {g["join_code"]: g for g in client.get("/api/v1/groups", headers=diya_h).json()}
    tmp_id = diya_groups["LIBTMP"]["id"]
    rec_tmp = client.post(f"/api/v1/groups/{tmp_id}/recommendations", headers=diya_h).json()
    assert rec_tmp["status"] == "READY"
    assert rec_tmp["memory_used"] is False


def test_stale_cart_price_drift_detected_and_synced(test_env):
    client, _, TestingSessionLocal = test_env
    aarav_h, _ = _login_headers(client, "aarav")
    pts = client.get("/api/v1/pickup-points").json()
    dosa = _find_item(client, "Classic Masala Dosa")

    g = client.post("/api/v1/groups", headers=aarav_h, json={"name": "Price Drift Check", "group_type": "PERMANENT"}).json()
    gid = g["id"]

    client.post(f"/api/v1/groups/{gid}/cart/items", headers=aarav_h, json={"menu_item_id": dosa["id"], "quantity": 1})

    # Simulate menu price update in DB after item was added to cart
    with TestingSessionLocal() as db:
        mi = db.scalars(select(MenuItem).where(MenuItem.id == dosa["id"])).first()
        assert mi is not None
        mi.price_paise = dosa["price_paise"] + 2500
        db.commit()

    cart = client.get(f"/api/v1/groups/{gid}/cart", headers=aarav_h).json()
    assert cart["items"][0]["price_changed"] is True
    assert cart["items"][0]["current_menu_price_paise"] == dosa["price_paise"] + 2500

    preview = client.post(
        f"/api/v1/groups/{gid}/orders/preview",
        headers=aarav_h,
        json={"pickup_point_id": pts[0]["id"]},
    ).json()
    assert preview["can_checkout"] is False
    assert len(preview["price_change_warnings"]) == 1

    # Sync prices -> checkout unblocked at new price
    synced = client.post(f"/api/v1/groups/{gid}/cart/sync-prices", headers=aarav_h).json()
    assert synced["items"][0]["price_changed"] is False
    assert synced["total_paise"] == dosa["price_paise"] + 2500

    ord_resp = client.post(
        f"/api/v1/groups/{gid}/orders",
        headers=aarav_h,
        json={"pickup_point_id": pts[0]["id"], "confirm_simulated_checkout": True},
    )
    assert ord_resp.status_code == 201
    assert ord_resp.json()["total_paise"] == dosa["price_paise"] + 2500


def test_inactive_assigned_member_blocks_checkout_and_double_checkout_rejected(test_env):
    client, _, TestingSessionLocal = test_env
    aarav_h, _ = _login_headers(client, "aarav")
    rohan_h, rohan_id = _login_headers(client, "rohan")
    pts = client.get("/api/v1/pickup-points").json()
    idli = _find_item(client, "Idli Sambar")

    g = client.post("/api/v1/groups", headers=aarav_h, json={"name": "Edge Case Group", "group_type": "TEMPORARY"}).json()
    gid = g["id"]
    client.post("/api/v1/groups/join", headers=rohan_h, json={"join_code": g["join_code"]})

    added = client.post(
        f"/api/v1/groups/{gid}/cart/items",
        headers=aarav_h,
        json={"menu_item_id": idli["id"], "quantity": 1, "assigned_member_id": rohan_id},
    ).json()
    item_id = added["items"][0]["id"]

    # Mark Rohan inactive in DB
    with TestingSessionLocal() as db:
        gm = db.scalars(
            select(GroupMember).where(GroupMember.group_id == gid, GroupMember.user_id == rohan_id)
        ).first()
        assert gm is not None
        gm.is_active = False
        db.commit()

    cart = client.get(f"/api/v1/groups/{gid}/cart", headers=aarav_h).json()
    assert cart["items"][0]["assigned_member_is_active"] is False

    blocked_preview = client.post(
        f"/api/v1/groups/{gid}/orders/preview",
        headers=aarav_h,
        json={"pickup_point_id": pts[0]["id"]},
    ).json()
    assert blocked_preview["can_checkout"] is False
    assert any("no longer an active member" in e for e in blocked_preview["validation_errors"])

    # Clear assignee -> checkout succeeds once; repeated checkout fails with 400
    client.patch(f"/api/v1/groups/{gid}/cart/items/{item_id}", headers=aarav_h, json={"clear_assigned_member": True})
    first = client.post(
        f"/api/v1/groups/{gid}/orders",
        headers=aarav_h,
        json={"pickup_point_id": pts[0]["id"], "confirm_simulated_checkout": True},
    )
    assert first.status_code == 201

    second = client.post(
        f"/api/v1/groups/{gid}/orders",
        headers=aarav_h,
        json={"pickup_point_id": pts[0]["id"], "confirm_simulated_checkout": True},
    )
    assert second.status_code == 400
    assert len(client.get(f"/api/v1/groups/{gid}/history", headers=aarav_h).json()) == 1


def test_expired_and_closed_temporary_group_reject_mutations(test_env):
    client, _, TestingSessionLocal = test_env
    aarav_h, _ = _login_headers(client, "aarav")
    diya_h, _ = _login_headers(client, "diya")
    idli = _find_item(client, "Idli Sambar")

    g = client.post("/api/v1/groups", headers=aarav_h, json={"name": "Expiring Temp", "group_type": "TEMPORARY"}).json()
    gid = g["id"]

    # Force expiry in the past
    with TestingSessionLocal() as db:
        grp = db.scalars(select(Group).where(Group.id == gid)).first()
        assert grp is not None
        grp.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    assert client.post("/api/v1/groups/join", headers=diya_h, json={"join_code": g["join_code"]}).status_code == 400
    assert client.post(f"/api/v1/groups/{gid}/cart/items", headers=aarav_h, json={"menu_item_id": idli["id"], "quantity": 1}).status_code == 400
    assert client.post(f"/api/v1/groups/{gid}/recommendations", headers=aarav_h).status_code == 400
    assert client.put(f"/api/v1/groups/{gid}/budget", headers=aarav_h, json={"amount_paise": 50000, "period": "ORDER"}).status_code == 400
    assert client.post(f"/api/v1/groups/{gid}/close", headers=aarav_h).status_code == 400


def test_generic_allergy_and_gluten_free_preview_validation_and_bad_inputs(test_env):
    client, _, TestingSessionLocal = test_env
    kabir_h, kabir_id = _login_headers(client, "kabir")
    pts = client.get("/api/v1/pickup-points").json()

    # Add a GLUTEN_FREE preference to Kabir and a temporary SHELLFISH dish to verify generic allergen check
    client.put(
        "/api/v1/users/preferences",
        headers=kabir_h,
        json={"cuisine_preferences": [], "dietary_tags": ["NON_VEG", "GLUTEN_FREE"], "allergy_tags": ["SHELLFISH"], "dislikes": []},
    )
    g = client.post("/api/v1/groups", headers=kabir_h, json={"name": "Safety Check", "group_type": "TEMPORARY"}).json()
    gid = g["id"]

    # Zero/negative qty -> 422; invalid menu id -> 404
    assert client.post(f"/api/v1/groups/{gid}/cart/items", headers=kabir_h, json={"menu_item_id": 1, "quantity": 0}).status_code == 422
    assert client.post(f"/api/v1/groups/{gid}/cart/items", headers=kabir_h, json={"menu_item_id": 1, "quantity": -2}).status_code == 422
    assert client.post(f"/api/v1/groups/{gid}/cart/items", headers=kabir_h, json={"menu_item_id": 999999, "quantity": 1}).status_code == 404

    # Add non-gluten-free item assigned to Kabir
    noodles = _find_item(client, "Veg Hakka Noodles")
    client.post(
        f"/api/v1/groups/{gid}/cart/items",
        headers=kabir_h,
        json={"menu_item_id": noodles["id"], "quantity": 1, "assigned_member_id": kabir_id},
    )
    preview = client.post(
        f"/api/v1/groups/{gid}/orders/preview",
        headers=kabir_h,
        json={"pickup_point_id": pts[0]["id"]},
    ).json()
    assert preview["can_checkout"] is False
    assert any("GLUTEN_FREE" in w["reason"] and w["severity"] == "BLOCKING" for w in preview["dietary_warnings"])

    # Also test health stage == 3
    health = client.get("/health").json()
    assert health["stage"] == 3
