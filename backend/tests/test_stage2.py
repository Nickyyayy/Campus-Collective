"""Automated Stage 2 backend tests covering Group Food Memory, Budget Intelligence,
C++/fallback engine edge cases, recommendation rules, and LLM safety fallback.
"""

from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from backend.cpp_bridge import (
    LineItemData,
    MemberPreferenceData,
    MenuCandidateData,
    calculate_member_splits,
    check_budget_feasibility,
    rank_candidates,
    score_preference_compatibility,
)
from backend.database import Base, get_db
from backend.food_memory import rebuild_group_food_memory
from backend.main import app
from backend.models import GroupFoodMemory, MenuItem, Order, Restaurant
from backend.seed import seed_database


@pytest.fixture()
def test_env(tmp_path: Path):
    """Create a fresh isolated SQLite test database and override FastAPI's get_db."""
    db_file = tmp_path / "test_stage2.db"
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


def test_permanent_group_zero_orders_not_enough_history_and_first_order_builds_memory(test_env):
    client, _, TestingSessionLocal = test_env
    aarav_h, _ = _login_headers(client, "aarav")
    diya_h, _ = _login_headers(client, "diya")

    g = client.post(
        "/api/v1/groups",
        headers=aarav_h,
        json={"name": "Hostel H4 Dinner", "group_type": "PERMANENT", "budget_paise": 60000},
    ).json()
    gid = g["id"]
    client.post("/api/v1/groups/join", headers=diya_h, json={"join_code": g["join_code"]})

    # 1. Zero completed orders -> NOT_ENOUGH_HISTORY & EMPTY memory
    rec0 = client.post(f"/api/v1/groups/{gid}/recommendations", headers=aarav_h).json()
    assert rec0["status"] == "NOT_ENOUGH_HISTORY"
    assert rec0["memory_used"] is False
    assert rec0["recommendations"] == []

    mem0 = client.get(f"/api/v1/groups/{gid}/food-memory", headers=aarav_h).json()
    assert mem0["status"] == "EMPTY"
    assert mem0["memory_available"] is False
    assert mem0["completed_order_count"] == 0

    # 2. Complete manual first order
    dosa = _find_item(client, "Classic Masala Dosa")
    pts = client.get("/api/v1/pickup-points").json()
    client.post(
        f"/api/v1/groups/{gid}/cart/items",
        headers=aarav_h,
        json={"menu_item_id": dosa["id"], "quantity": 2},
    )
    order1 = client.post(
        f"/api/v1/groups/{gid}/orders",
        headers=aarav_h,
        json={"pickup_point_id": pts[0]["id"], "confirm_simulated_checkout": True},
    )
    assert order1.status_code == 201

    # Memory is created and populated
    mem1 = client.get(f"/api/v1/groups/{gid}/food-memory", headers=aarav_h).json()
    assert mem1["status"] == "READY"
    assert mem1["memory_available"] is True
    assert mem1["completed_order_count"] == 1
    assert mem1["favorite_cuisines"][0]["cuisine"] == "South Indian"
    assert mem1["frequent_dishes"][0]["name"] == "Classic Masala Dosa"
    assert mem1["repeated_restaurants"][0]["restaurant_name"] == "Dosa & Co. Express"
    assert mem1["spending_patterns"]["total_spent_paise"] == dosa["price_paise"] * 2
    assert len(mem1["common_meal_times"]) == 1
    assert len(mem1["recent_choices"]) == 1

    # Idempotent rebuild check
    with TestingSessionLocal() as db:
        rebuild_group_food_memory(db, gid)
        db.commit()
        mem_rows = db.scalars(select(GroupFoodMemory).where(GroupFoodMemory.group_id == gid)).all()
        assert len(mem_rows) == 1
        assert mem_rows[0].completed_order_count == 1

    # 3. Second order can request recommendations using memory
    rec1 = client.post(
        f"/api/v1/groups/{gid}/recommendations",
        headers=aarav_h,
        json={"meal_occasion": "BREAKFAST"},
    )
    assert rec1.status_code == 200
    body = rec1.json()
    assert body["status"] == "READY"
    assert body["memory_used"] is True
    assert len(body["recommendations"]) > 0
    for rec in body["recommendations"]:
        assert {"menu_item_id", "name", "restaurant_name", "price_paise", "group_score", "explanation"}.issubset(
            rec.keys()
        )


def test_cancelled_and_incomplete_orders_do_not_update_memory_or_spending(test_env):
    client, _, TestingSessionLocal = test_env
    aarav_h, aarav_id = _login_headers(client, "aarav")

    g = client.post(
        "/api/v1/groups",
        headers=aarav_h,
        json={"name": "Budget Watchers", "group_type": "PERMANENT", "budget_paise": 50000},
    ).json()
    gid = g["id"]

    pts = client.get("/api/v1/pickup-points").json()
    cart = client.get(f"/api/v1/groups/{gid}/cart", headers=aarav_h).json()

    # Insert CANCELLED and PENDING orders directly to simulate non-completed orders
    with TestingSessionLocal() as db:
        db.add(
            Order(
                group_id=gid,
                cart_id=cart["id"],
                placed_by_user_id=aarav_id,
                status="CANCELLED",
                subtotal_paise=25000,
                total_paise=25000,
                pickup_point_id=pts[0]["id"],
                is_simulated=True,
                created_at=datetime.now(timezone.utc),
                completed_at=None,
            )
        )
        db.add(
            Order(
                group_id=gid,
                cart_id=cart["id"],
                placed_by_user_id=aarav_id,
                status="PENDING",
                subtotal_paise=18000,
                total_paise=18000,
                pickup_point_id=pts[0]["id"],
                is_simulated=True,
                created_at=datetime.now(timezone.utc),
                completed_at=None,
            )
        )
        db.commit()
        rebuild_group_food_memory(db, gid)
        db.commit()

    mem = client.get(f"/api/v1/groups/{gid}/food-memory", headers=aarav_h).json()
    assert mem["status"] == "EMPTY"
    assert mem["completed_order_count"] == 0

    bud = client.get(f"/api/v1/groups/{gid}/budget", headers=aarav_h).json()
    assert bud["completed_spent_paise"] == 0
    assert bud["completed_order_count"] == 0
    assert bud["remaining_after_completed_paise"] == 50000

    rec = client.post(f"/api/v1/groups/{gid}/recommendations", headers=aarav_h).json()
    assert rec["status"] == "NOT_ENOUGH_HISTORY"


def test_temporary_group_recommendations_without_persistent_memory(test_env):
    client, _, TestingSessionLocal = test_env
    aarav_h, _ = _login_headers(client, "aarav")
    diya_h, _ = _login_headers(client, "diya")

    g = client.post(
        "/api/v1/groups",
        headers=aarav_h,
        json={"name": "Quick Library Snack", "group_type": "TEMPORARY", "budget_paise": 40000},
    ).json()
    gid = g["id"]
    client.post("/api/v1/groups/join", headers=diya_h, json={"join_code": g["join_code"]})

    # Temporary group recommendations work immediately without history and memory_used=False
    rec = client.post(
        f"/api/v1/groups/{gid}/recommendations",
        headers=aarav_h,
        json={"meal_occasion": "SNACKS"},
    ).json()
    assert rec["status"] == "READY"
    assert rec["memory_used"] is False
    assert len(rec["recommendations"]) > 0

    # Complete an order and check memory is still NOT maintained
    idli = _find_item(client, "Idli Sambar")
    pts = client.get("/api/v1/pickup-points").json()
    client.post(
        f"/api/v1/groups/{gid}/cart/items",
        headers=aarav_h,
        json={"menu_item_id": idli["id"], "quantity": 1},
    )
    client.post(
        f"/api/v1/groups/{gid}/orders",
        headers=aarav_h,
        json={"pickup_point_id": pts[0]["id"], "confirm_simulated_checkout": True},
    )

    mem = client.get(f"/api/v1/groups/{gid}/food-memory", headers=aarav_h).json()
    assert mem["status"] == "NOT_APPLICABLE_TEMPORARY"
    assert mem["memory_available"] is False

    with TestingSessionLocal() as db:
        row = db.scalars(select(GroupFoodMemory).where(GroupFoodMemory.group_id == gid)).first()
        assert row is None


def test_allergies_and_current_restrictions_override_historical_memory(test_env):
    client, _, _ = test_env
    rohan_h, _ = _login_headers(client, "rohan")  # NON_VEG, no allergies
    diya_h, _ = _login_headers(client, "diya")    # VEG, PEANUTS allergy
    meera_h, _ = _login_headers(client, "meera")  # VEGAN, DAIRY allergy

    g = client.post(
        "/api/v1/groups",
        headers=rohan_h,
        json={"name": "Evolving Squad", "group_type": "PERMANENT"},
    ).json()
    gid = g["id"]

    # Order 1: Rohan orders Chicken Tikka Kathi Roll + Kung Pao Tofu (Peanut)
    chicken = _find_item(client, "Chicken Tikka Kathi Roll")
    peanut_tofu = _find_item(client, "Kung Pao Tofu")
    pts = client.get("/api/v1/pickup-points").json()

    client.post(f"/api/v1/groups/{gid}/cart/items", headers=rohan_h, json={"menu_item_id": chicken["id"], "quantity": 1})
    client.post(f"/api/v1/groups/{gid}/cart/items", headers=rohan_h, json={"menu_item_id": peanut_tofu["id"], "quantity": 1})
    client.post(
        f"/api/v1/groups/{gid}/orders",
        headers=rohan_h,
        json={"pickup_point_id": pts[0]["id"], "confirm_simulated_checkout": True},
    )

    # Now Diya (VEG + PEANUTS) and Meera (VEGAN + DAIRY) join
    client.post("/api/v1/groups/join", headers=diya_h, json={"join_code": g["join_code"]})
    client.post("/api/v1/groups/join", headers=meera_h, json={"join_code": g["join_code"]})

    rec = client.post(
        f"/api/v1/groups/{gid}/recommendations",
        headers=rohan_h,
        json={"max_results": 20},
    ).json()
    assert rec["status"] == "READY"
    assert rec["memory_used"] is True

    # Historical NON_VEG, CONTAINS_PEANUTS, and CONTAINS_DAIRY items MUST all be excluded
    for item in rec["recommendations"]:
        tags = set(item["dietary_tags"])
        assert "NON_VEG" not in tags
        assert "CONTAINS_PEANUTS" not in tags
        assert "CONTAINS_DAIRY" not in tags
        assert item["menu_item_id"] != chicken["id"]
        assert item["menu_item_id"] != peanut_tofu["id"]

    # Even if Rohan adds a brand-new GLUTEN_FREE restriction, memory must not override it
    client.put(
        "/api/v1/users/preferences",
        headers=rohan_h,
        json={
            "cuisine_preferences": ["North Indian"],
            "dietary_tags": ["NON_VEG", "GLUTEN_FREE"],
            "allergy_tags": [],
            "dislikes": [],
        },
    )
    rec_gf = client.post(
        f"/api/v1/groups/{gid}/recommendations",
        headers=rohan_h,
        json={"max_results": 20},
    ).json()
    assert rec_gf["status"] == "READY"
    for item in rec_gf["recommendations"]:
        assert "GLUTEN_FREE" in item["dietary_tags"]


def test_budget_filtering_and_cart_exceeds_warning(test_env):
    client, _, _ = test_env
    aarav_h, _ = _login_headers(client, "aarav")

    # Budget ₹100 (10000 paise): only items <= ₹100 should be recommended
    g = client.post(
        "/api/v1/groups",
        headers=aarav_h,
        json={"name": "Tight Budget Club", "group_type": "TEMPORARY", "budget_paise": 10000},
    ).json()
    gid = g["id"]

    rec = client.post(
        f"/api/v1/groups/{gid}/recommendations",
        headers=aarav_h,
        json={"max_results": 20},
    ).json()
    assert rec["status"] == "READY"
    assert all(r["price_paise"] <= 10000 for r in rec["recommendations"])

    # Add a ₹165 item to cart -> budget warning and remaining budget < 0 -> NO_VALID_CANDIDATES
    paneer = _find_item(client, "Paneer Butter Masala Bowl")
    client.post(
        f"/api/v1/groups/{gid}/cart/items",
        headers=aarav_h,
        json={"menu_item_id": paneer["id"], "quantity": 1},
    )
    bud = client.get(f"/api/v1/groups/{gid}/budget", headers=aarav_h).json()
    assert bud["cart_exceeds_budget"] is True
    assert bud["affordability_status"] == "OVER_BUDGET"
    assert bud["remaining_with_cart_paise"] == 10000 - paneer["price_paise"]
    assert len(bud["warnings"]) >= 1

    rec_empty = client.post(f"/api/v1/groups/{gid}/recommendations", headers=aarav_h).json()
    assert rec_empty["status"] == "NO_VALID_CANDIDATES"
    assert rec_empty["recommendations"] == []


def test_llm_failure_and_invalid_candidate_ids_fallback(test_env, monkeypatch):
    client, _, _ = test_env
    aarav_h, _ = _login_headers(client, "aarav")
    g = client.post(
        "/api/v1/groups",
        headers=aarav_h,
        json={"name": "AI Fallback Squad", "group_type": "TEMPORARY"},
    ).json()
    gid = g["id"]

    # Case 1: Provider timeout/error -> deterministic fallback succeeds
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setenv("AI_API_KEY", "fake-test-key")

    def _raise_timeout(*_args, **_kwargs):
        raise httpx.ReadTimeout("Simulated LLM timeout")

    monkeypatch.setattr(httpx, "post", _raise_timeout)
    resp_err = client.post(f"/api/v1/groups/{gid}/recommendations", headers=aarav_h)
    assert resp_err.status_code == 200
    data_err = resp_err.json()
    assert data_err["status"] == "READY"
    assert data_err["ai_provider_used"] == "none"
    assert len(data_err["recommendations"]) > 0
    assert all(r["explanation"] for r in data_err["recommendations"])

    # Case 2: LLM returns hallucinated/invalid candidate IDs -> rejected, deterministic fallback used
    class _FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": '{"explanations": [{"menu_item_id": 999999, "explanation": "Invented Pizza"}]}'
                        }
                    }
                ]
            }

    monkeypatch.setattr(httpx, "post", lambda *_a, **_kw: _FakeResp())
    resp_bad_ids = client.post(f"/api/v1/groups/{gid}/recommendations", headers=aarav_h)
    assert resp_bad_ids.status_code == 200
    data_bad = resp_bad_ids.json()
    assert data_bad["status"] == "READY"
    assert data_bad["ai_provider_used"] == "none"
    assert all(r["menu_item_id"] != 999999 for r in data_bad["recommendations"])
    assert all("Invented Pizza" not in r["explanation"] for r in data_bad["recommendations"])


def test_cpp_bridge_budget_ranking_and_splits_edge_cases():
    # Empty candidate list & zero members
    bf_empty = check_budget_feasibility(10000, 2000, [], active_member_count=0, force_fallback=True)
    assert bf_empty.feasible is True
    assert bf_empty.candidate_total_paise == 0
    assert bf_empty.remaining_paise == 8000

    # Zero budget with non-zero item
    bf_zero = check_budget_feasibility(0, 0, [5000], active_member_count=1, force_fallback=True)
    assert bf_zero.feasible is False
    assert bf_zero.remaining_paise == -5000

    # Exact budget total
    bf_exact = check_budget_feasibility(30000, 15000, [10000, 5000], active_member_count=2, force_fallback=True)
    assert bf_exact.feasible is True
    assert bf_exact.remaining_paise == 0
    assert bf_exact.utilization_ratio == 1.0

    # Empty candidates & empty group ranking
    assert rank_candidates([], [], 10000, True, "LUNCH", False, force_fallback=True) == []

    # Repetition penalty lowers repeated item below fresh alternative from same cuisine
    dosa = MenuCandidateData(
        menu_item_id=1,
        restaurant_id=2,
        name="Classic Masala Dosa",
        restaurant_name="Dosa & Co.",
        cuisine="South Indian",
        category="Dosa",
        price_paise=9500,
        dietary_tags=["VEG", "VEGAN"],
        is_available=True,
        memory_item_count=2,
        memory_restaurant_count=2,
        memory_cuisine_share=0.6,
        ordered_most_recently=True,
    )
    idli = MenuCandidateData(
        menu_item_id=2,
        restaurant_id=2,
        name="Idli Sambar Plate",
        restaurant_name="Dosa & Co.",
        cuisine="South Indian",
        category="Breakfast",
        price_paise=7000,
        dietary_tags=["VEG", "VEGAN"],
        is_available=True,
        memory_item_count=0,
        memory_restaurant_count=2,
        memory_cuisine_share=0.6,
        ordered_most_recently=False,
    )
    member = MemberPreferenceData(
        user_id=1,
        cuisine_preferences=["South Indian"],
        dietary_tags=["VEG"],
        allergy_tags=[],
        dislikes=[],
    )
    ranked = rank_candidates(
        [dosa, idli], [member], 15000, True, "BREAKFAST", True, force_fallback=True
    )
    assert len(ranked) == 2
    assert ranked[0].menu_item_id == 2
    assert ranked[1].repetition_penalty > ranked[0].repetition_penalty

    # Preference compatibility rejects unavailable item
    unavail = MenuCandidateData(
        menu_item_id=3,
        restaurant_id=2,
        name="Unavailable Dish",
        restaurant_name="Dosa & Co.",
        cuisine="South Indian",
        category="Dosa",
        price_paise=8000,
        dietary_tags=["VEG"],
        is_available=False,
    )
    assert score_preference_compatibility(unavail, [member], force_fallback=True).is_safe is False

    # Equal-split integer paise remainder distribution & duplicate items
    split = calculate_member_splits(
        [10, 20, 30],
        [LineItemData(10, 10000, 1), LineItemData(20, 5000, 2)],
        force_fallback=True,
    )
    assert split.subtotal_paise == 20000
    assert [m.equal_split_paise for m in split.member_splits] == [6667, 6667, 6666]
    assert [m.item_based_paise for m in split.member_splits] == [10000, 10000, 0]
