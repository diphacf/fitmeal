"""Luồng dinh dưỡng cá nhân: nhu cầu mỗi ngày, dị ứng, tinh chỉnh khẩu phần, gói theo thể trạng."""
from datetime import date, timedelta

from backend.models import Meal, Order, OrderItem, SubscriptionMenuChange, User
from backend.services import nutrition
from tests.conftest import ORDER, PROFILE, make_meal

TOMORROW = str(date.today() + timedelta(days=1))
CHICKEN = [["Ức gà", 150, 165], ["Cơm trắng", 150, 195], ["Bông cải xanh", 100, 34], ["Dầu olive", 5, 44],
           ["Sốt tiêu chanh", 15, 10]]
SALMON = [["Cá hồi", 150, 300], ["Cơm trắng", 150, 195], ["Cà chua bi", 50, 9], ["Hummus", 30, 60]]
SUB_BODY = {"plan_type": "gym", "duration_days": 7, "start_date": TOMORROW, "payment_method": "momo",
            "delivery_address": "12 Lê Lợi, Quận 1"}


def add_meals(db):
    """Hai món gym có nguyên liệu: gà (không dị ứng) và cá hồi + hummus (cá, mè)."""
    db.add_all([make_meal("Gà cơm", "gym", 65000, calories=520, protein_g=42, carbs_g=55, fat_g=10, ingredients=CHICKEN,
                          cogs_estimate=27950),
                make_meal("Cá hồi cơm", "gym", 85000, calories=600, protein_g=35, carbs_g=60, fat_g=22,
                          ingredients=SALMON, cogs_estimate=36000)])
    db.commit()
    return db.query(Meal).filter_by(name="Gà cơm").one(), db.query(Meal).filter_by(name="Cá hồi cơm").one()


def own_targets(meal):
    return dict(calories=meal.calories, protein_g=meal.protein_g, carbs_g=meal.carbs_g,
                fiber_g=round(nutrition.meal_fiber(meal)), fat_g=meal.fat_g)


# ---------- nhu cầu mỗi ngày ----------
def test_targets_math_male_70kg_keep_fit():
    t = nutrition.targets(**PROFILE)
    assert t["bmr"] == 1673.75 and t["tdee"] == 2594 and t["calories"] == 2590
    assert t["protein_g"] == 112 and t["fiber_g"] == 36
    assert 4 * t["protein_g"] + 4 * t["carbs_g"] + 9 * t["fat_g"] in range(2570, 2611)


def test_targets_endpoint_returns_slot_split(client):
    body = client.post("/api/nutrition/targets", json=PROFILE).json()
    assert body["calories"] == 2590
    assert body["slots"]["trua"]["calories"] == 1036 and body["slots"]["sang"]["calories"] == 648


def test_targets_endpoint_rejects_out_of_range(client):
    response = client.post("/api/nutrition/targets", json={**PROFILE, "height_cm": 300})
    assert response.status_code == 400 and response.json()["detail"].startswith("Chiều cao")


def test_allergen_list(client):
    keys = [a["key"] for a in client.get("/api/nutrition/allergens").json()]
    assert len(keys) == 9 and "fish" in keys


# ---------- dị ứng và xơ ----------
def test_allergen_keywords():
    def allergens(*names):
        return nutrition.meal_allergens(Meal(ingredients=[[n, 100, 100] for n in names]))
    assert allergens("Cà chua bi") == []
    assert allergens("Cá hồi") == ["fish"]
    assert set(allergens("Hummus", "Pita")) == {"sesame", "gluten"}
    assert allergens("Tôm", "Trứng gà") == ["shellfish", "egg"]


def test_meal_api_has_fiber_and_allergens(client, db):
    add_meals(db)
    meals = {m["name"]: m for m in client.get("/api/meals", params={"q": "cơm"}).json()}
    assert meals["Cá hồi cơm"]["allergens"] == ["fish", "sesame"]
    assert meals["Gà cơm"]["allergens"] == [] and meals["Gà cơm"]["fiber_g"] == 3.1  # 150 g cơm x 0,4% + 100 g rau x 2,5%


# ---------- tinh chỉnh khẩu phần ----------
def test_customize_standard_targets_keeps_price(client, db):
    chicken, _ = add_meals(db)
    result = client.post(f"/api/meals/{chicken.id}/customize", json=own_targets(chicken)).json()
    assert "cogs" not in result and result["standard_price"] == 65000
    assert result["price"] >= 65000 * 0.8 and result["price"] > chicken.cogs_estimate
    assert abs(result["nutrition"]["protein_g"] - 42) <= 1 and result["summary"].startswith("Tinh chỉnh: ")


def test_customize_more_protein_costs_more_and_warns_at_limit(client, db):
    chicken, _ = add_meals(db)
    base = own_targets(chicken)
    more = client.post(f"/api/meals/{chicken.id}/customize", json={**base, "protein_g": 60}).json()
    same = client.post(f"/api/meals/{chicken.id}/customize", json=base).json()
    assert more["price"] > same["price"] and more["nutrition"]["protein_g"] > 42
    extreme = client.post(f"/api/meals/{chicken.id}/customize", json={**base, "protein_g": 150}).json()
    assert any("đạm" in w for w in extreme["warnings"])  # món chỉ nhân đôi được phần thịt


def test_customize_errors(client, db):
    chicken, _ = add_meals(db)
    assert client.post(f"/api/meals/{chicken.id}/customize", json={**own_targets(chicken), "calories": 50}).status_code == 400
    assert client.post("/api/meals/4/customize", json=own_targets(chicken)).status_code == 404  # meal 4 là gói
    assert client.post("/api/meals/1/customize", json=own_targets(chicken)).status_code == 400  # món không có nguyên liệu


def test_order_recomputes_custom_price_ignoring_client(client, customer, db):
    chicken, _ = add_meals(db)
    goal = {**own_targets(chicken), "protein_g": 60}
    quoted = client.post(f"/api/meals/{chicken.id}/customize", json=goal).json()["price"]
    item = {"meal_id": chicken.id, "quantity": 2, "custom": goal, "price": 1, "unit_price": 1}
    body = client.post("/api/orders", headers=customer, json={**ORDER, "items": [item]}).json()
    assert body["subtotal"] == quoted * 2
    line = db.query(OrderItem).filter_by(order_id=body["order_id"]).one()
    assert line.unit_price == quoted and "Tinh chỉnh:" in line.options and line.unit_cogs > chicken.cogs_estimate


def test_order_rejects_allergen_meal(client, customer, db):
    _, salmon = add_meals(db)
    db.get(User, 2).allergies = ["fish"]
    db.commit()
    response = client.post("/api/orders", headers=customer, json={**ORDER, "items": [{"meal_id": salmon.id, "quantity": 1}]})
    assert response.status_code == 400 and response.json()["detail"] == (
        "Món Cá hồi cơm có Cá, thuộc danh sách dị ứng của bạn")


# ---------- hồ sơ ----------
def test_register_requires_profile(client):
    body = {"email": "moi@example.com", "password": "Password123", "full_name": "Mới", "privacy_consent": True}
    assert client.post("/api/auth/register", json=body).status_code == 400


def test_register_with_allergies_returns_targets(client):
    body = {"email": "moi@example.com", "password": "Password123", "full_name": "Mới", "privacy_consent": True,
            **PROFILE, "allergies": ["fish", "egg"]}
    user = client.post("/api/auth/register", json=body).json()["user"]
    assert user["nutrition_targets"]["calories"] == 2590 and user["allergy_labels"] == ["Cá", "Trứng"]


def test_update_profile(client, customer):
    response = client.put("/api/auth/me/profile", headers=customer,
                          json={**PROFILE, "goal": "cutting", "weight_kg": 80, "allergies": ["milk"]})
    assert response.status_code == 200
    me = client.get("/api/auth/me", headers=customer).json()
    assert me["goal"] == "cutting" and me["allergy_labels"] == ["Sữa và chế phẩm sữa"]
    assert me["nutrition_targets"]["protein_g"] == 176


def test_update_profile_rejects_bad_allergen_and_anonymous(client, customer):
    assert client.put("/api/auth/me/profile", headers=customer, json={**PROFILE, "allergies": ["gold"]}).status_code == 400
    assert client.put("/api/auth/me/profile", json=PROFILE).status_code == 401


# ---------- gói theo thể trạng ----------
def preview(client, headers, plan="gym", days=7, start=TOMORROW):
    return client.post("/api/subscriptions/preview", headers=headers,
                       json={"plan_type": plan, "duration_days": days, "start_date": start})


def test_preview_builds_personal_plan(client, customer, db):
    add_meals(db)
    plan = preview(client, customer).json()
    assert len(plan["days"]) == 7 and plan["targets"]["calories"] == 2590
    assert [s["meal_slot"] for s in plan["days"][0]["slots"]] == ["sang", "trua", "toi"]
    assert plan["total_price"] == plan["daily_price"] * 7 and "cogs" not in plan and "package" not in plan
    for day in plan["days"]:
        ids = [s["meal_id"] for s in day["slots"]]
        assert ids[0] != ids[1] and ids[1] != ids[2]


def test_preview_excludes_allergen_meals(client, customer, db):
    _, salmon = add_meals(db)
    db.get(User, 2).allergies = ["fish"]
    db.commit()
    plan = preview(client, customer).json()
    assert salmon.id not in {s["meal_id"] for d in plan["days"] for s in d["slots"]}
    assert plan["excluded_allergens"] == ["Cá"]


def test_preview_conflicts(client, customer, db):
    db.get(User, 2).allergies = ["fish"]
    db.query(Meal).filter_by(name="Ức gà").one().ingredients = [["Cá ngừ", 100, 100]]
    db.commit()
    assert preview(client, customer).status_code == 409  # mọi món Gym đều chứa cá
    db.get(User, 2).height_cm = None
    db.commit()
    response = preview(client, customer)
    assert response.status_code == 409 and "chỉ số cơ thể" in response.json()["detail"]
    assert preview(client, customer, start="2020-01-01").status_code == 400


def test_subscribe_persists_every_slot_with_personal_price(client, customer, db):
    add_meals(db)
    plan = preview(client, customer).json()
    body = client.post("/api/subscriptions", headers=customer, json={**SUB_BODY, "total_price": 1}).json()
    assert body["total_price"] == plan["total_price"] and body["daily_price"] == plan["daily_price"]
    assert db.query(SubscriptionMenuChange).filter_by(subscription_id=body["subscription_id"]).count() == 21
    assert db.get(Order, body["order_id"]).total_price == plan["total_price"]


def test_subscribe_needs_profile(client, customer, db):
    db.get(User, 2).weight_kg = None
    db.commit()
    assert client.post("/api/subscriptions", headers=customer, json=SUB_BODY).status_code == 409


def test_change_menu_rejects_allergen_meal(client, customer, db):
    _, salmon = add_meals(db)
    sub_id = client.post("/api/subscriptions", headers=customer, json=SUB_BODY).json()["subscription_id"]
    db.get(User, 2).allergies = ["fish"]
    db.commit()
    response = client.patch(f"/api/subscriptions/{sub_id}/menu", headers=customer,
                            json={"date": TOMORROW, "meal_slot": "trua", "new_meal_id": salmon.id})
    assert response.status_code == 400 and "dị ứng" in response.json()["detail"]
