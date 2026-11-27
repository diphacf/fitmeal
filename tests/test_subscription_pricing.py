"""Giá gói định kỳ theo lượng nguyên liệu cần cho thể trạng (nutrition.plan_price) và API /quotes."""
from backend.models import Meal
from backend.services import nutrition

INGREDIENTS = [["Ức gà", 150, 165], ["Gạo lứt", 120, 150], ["Bông cải xanh", 80, 27], ["Dầu olive", 5, 44]]


def meal(i):
    return Meal(id=i, name=f"Món {i}", diet_type="gym", meal_type="retail", new_price=65000, cogs_estimate=27000,
                calories=386, protein_g=40, carbs_g=40, fat_g=8, ingredients=INGREDIENTS)


PACKAGE = Meal(id=99, name="Gói Gym 7 ngày", diet_type="gym", meal_type="subscription", new_price=1295000,
               cogs_estimate=550000, calories=2100, protein_g=140, carbs_g=200, fat_g=55)


def test_sample_profile_pays_standard_price():
    daily, _, menu = nutrition.plan_price(PACKAGE, [meal(1), meal(2)], nutrition.package_targets(PACKAGE), 7)
    assert daily == 185000 and len(menu) == 7 and len(menu[0]) == 3


def test_bigger_body_needs_more_ingredients_and_pays_more():
    small = nutrition.targets(158, 48, 30, "female", "sedentary", "cutting")
    big = nutrition.targets(182, 90, 25, "male", "very_active", "bulking")
    meals = [meal(1), meal(2)]
    p_small, cogs_small, _ = nutrition.plan_price(PACKAGE, meals, small, 7)
    p_big, cogs_big, _ = nutrition.plan_price(PACKAGE, meals, big, 7)
    assert p_small < 185000 < p_big and cogs_small < cogs_big
    assert 0.8 * 185000 <= p_small and p_big <= 1.5 * 185000 + 1000


def test_guest_gets_standard_quotes(client):
    data = client.get("/api/subscriptions/quotes").json()
    assert data["targets"] is None
    (quote,) = data["quotes"]
    assert quote["personal"] is False and quote["daily_price"] == quote["standard_daily_price"] == 195000


def test_logged_in_quote_matches_preview(client, customer):
    data = client.get("/api/subscriptions/quotes", headers=customer).json()
    (quote,) = data["quotes"]
    assert data["targets"] and quote["personal"] is True
    preview = client.post("/api/subscriptions/preview", headers=customer,
                          json={"plan_type": "gym", "duration_days": 7, "start_date": "2099-01-01"}).json()
    assert preview["daily_price"] == quote["daily_price"] and preview["total_price"] == quote["total_price"]


def test_quotes_with_bad_token_fall_back_to_standard(client):
    data = client.get("/api/subscriptions/quotes", headers={"Authorization": "Bearer sai"}).json()
    assert data["targets"] is None and data["quotes"][0]["personal"] is False
