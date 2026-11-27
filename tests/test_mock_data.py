"""Mock data phải khớp Bảng 7.3 (docs/IMPLEMENTATION_PLAN.md M1)."""
import csv
import json
from collections import defaultdict
from pathlib import Path

import pytest

MOCK = Path(__file__).resolve().parent.parent / "mock_data"


def read(name):
    with open(MOCK / f"{name}.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


PLAN = {int(r["month"]): r for r in read("plan_monthly_targets")}
ORDERS = read("orders")
ITEMS = read("order_items")
PAID = {o["id"]: o for o in ORDERS if o["status"] == "paid"}


def monthly(value):
    totals = defaultdict(int)
    for item in ITEMS:
        if item["order_id"] in PAID:
            totals[int(PAID[item["order_id"]]["created_at"][5:7])] += value(item)
    return totals


@pytest.mark.parametrize("month", range(1, 11))
def test_revenue_and_cogs_match_plan(month):
    revenue = monthly(lambda i: int(i["quantity"]) * int(i["unit_price"]))[month]
    cogs = monthly(lambda i: int(i["quantity"]) * int(i["unit_cogs"]))[month]
    plan = PLAN[month]
    assert abs(revenue / int(plan["planned_revenue"]) - 1) <= 0.005
    assert abs(cogs / int(plan["planned_variable_cost"]) - 1) <= 0.01


def test_subscription_share_near_60_percent_late_in_plan():
    revenue = defaultdict(int)
    for item in ITEMS:
        order = PAID.get(item["order_id"])
        if order and int(order["created_at"][5:7]) >= 6:
            revenue[order["order_type"]] += int(item["quantity"]) * int(item["unit_price"])
    share = revenue["subscription"] / sum(revenue.values())
    assert 0.57 <= share <= 0.65


def test_meal_catalog():
    meals = read("meals")
    retail = [m for m in meals if m["meal_type"] == "retail"]
    mains = [m for m in retail if m["category"] != "Món kèm"]  # món kèm (trứng, khoai, rau) không tính giá trung bình
    assert len(retail) == 14 and len(meals) == 23
    assert {m["diet_type"] for m in retail} == {"chay", "man", "gym"}
    assert abs(sum(int(m["new_price"]) for m in mains) / len(mains) - 65000) <= 1000
    assert all(int(m["old_price"]) > int(m["new_price"]) for m in retail)
    for meal in retail:  # calo của món bằng tổng bảng nguyên liệu
        assert int(meal["calories"]) == sum(row[2] for row in json.loads(meal["ingredients"]))
    stocks = [int(m["stock"]) for m in meals]
    assert stocks.count(0) == 1 and sum(0 < s < 10 for s in stocks) == 3


def test_subscription_prices():
    """Giá gói chuẩn 140/155/185 nghìn/ngày; giá từng khách đổi theo thể trạng trong khoảng 80–150% giá chuẩn."""
    standard = {"chay": 140000, "man": 155000, "gym": 185000}
    packages = [m for m in read("meals") if m["meal_type"] == "subscription"]
    assert all(int(m["new_price"]) == standard[m["diet_type"]] * int(m["name"].split()[-2]) for m in packages)
    subs = read("subscriptions")
    assert len({s["daily_price"] for s in subs}) > 10  # giá không còn cố định theo gói
    for sub in subs:
        daily = int(sub["daily_price"])
        assert 0.8 * standard[sub["plan_type"]] <= daily <= 1.5 * standard[sub["plan_type"]] + 1000 and daily % 1000 == 0
        assert int(sub["total_price"]) == daily * int(sub["duration_days"])
    total_of = {o["id"]: int(s["total_price"]) for s in subs for o in ORDERS if o["subscription_id"] == s["id"]}
    for item in ITEMS:
        if item["order_id"] in total_of:
            assert int(item["unit_price"]) == total_of[item["order_id"]]


def test_customers_have_body_profile():
    customers = [u for u in read("users") if u["role"] == "customer"]
    assert all(u["height_cm"] and u["weight_kg"] and u["goal"] for u in customers)


def test_users_and_order_extras():
    users = read("users")
    assert len(users) == 300 and sum(u["role"] == "admin" for u in users) == 1
    assert all(u["password_hash"].startswith("$2b$") for u in users)
    assert any(int(o["platform_fee"]) > 0 for o in ORDERS)
    assert all(o["platform_fee"] == "0" for o in ORDERS if o["sales_channel"] == "website")
    assert any(s["renewed_from_id"] for s in read("subscriptions"))
    assert all(i["batch_code"] for i in ITEMS)


def test_total_price_formula():
    subtotal = defaultdict(int)
    for item in ITEMS:
        subtotal[item["order_id"]] += int(item["quantity"]) * int(item["unit_price"])
    for order in ORDERS:
        assert int(order["total_price"]) == subtotal[order["id"]] + int(order["shipping_fee"]) - int(order["discount_amount"])


def test_expected_kpis_story():
    kpis = json.loads((MOCK / "expected_kpis.json").read_text(encoding="utf-8"))
    by_diet = kpis["revenue_by_diet"]
    assert by_diet["gym"] > by_diet["man"] > by_diet["chay"]  # Gói Gym doanh thu cao nhất (giả định của bộ mock)
    assert abs(kpis["total_net_profit"] - 100_000_000) / 100_000_000 <= 0.01  # tổng lợi nhuận 10 tháng ≈ 100 triệu


def test_static_catalog_hides_cost_and_keeps_all_meals():
    from scripts.build_static import build_catalog
    catalog = build_catalog()
    assert len(catalog["meals"]) == 23
    assert all("cogs_estimate" not in meal for meal in catalog["meals"])


def test_static_catalog_has_same_allergens_as_api():
    """Bản GitHub Pages không có backend: danh sách dị ứng phải nằm sẵn trong catalog.json và khớp API."""
    from backend.services.nutrition import ALLERGENS
    from scripts.build_static import build_catalog
    assert build_catalog()["allergens"] == [{"key": key, "label": label} for key, (label, _) in ALLERGENS.items()]
