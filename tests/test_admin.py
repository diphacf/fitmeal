from datetime import date

from backend.models import AuditLog, Order, Subscription
from backend.routers.admin import mask_phone
from tests.conftest import ORDER

MEAL = dict(name="Món mới", diet_type="chay", old_price=80000, new_price=60000, calories=400, protein_g=20, carbs_g=50,
            fat_g=8, image_url="/x.jpg")


def test_mask_phone():
    assert mask_phone("0981234123") == "098****123"
    assert mask_phone(None) is None


def test_dashboard(client, admin):
    data = client.get("/api/admin/dashboard", headers=admin).json()
    assert data["customers"] == 2 and data["revenue"] == 0
    assert [m["name"] for m in data["low_stock"]] == ["Cá hồi"]


def test_dashboard_avg_daily_price_by_plan(client, admin, db):
    def sub(price, status):
        return Subscription(plan_type="gym", duration_days=7, daily_price=price, total_price=price * 7,
                            start_date=date.today(), end_date=date.today(), status=status)
    db.add_all([sub(180000, "active"), sub(200000, "completed"), sub(999999, "pending")])  # pending không tính
    db.commit()
    plan = next(p for p in client.get("/api/admin/dashboard", headers=admin).json()["subscriptions_by_plan"]
                if p["plan"] == "gym")
    assert plan["paid"] == 2 and plan["avg_daily_price"] == 190000
    assert plan["standard_daily_price"] == 195000  # 1.365.000 / 7


def test_meal_crud(client, admin):
    created = client.post("/api/admin/meals", headers=admin, json=MEAL)
    assert created.status_code == 201
    meal_id = created.json()["id"]
    updated = client.put(f"/api/admin/meals/{meal_id}", headers=admin, json={**MEAL, "new_price": 55000})
    assert updated.json()["new_price"] == 55000
    assert client.delete(f"/api/admin/meals/{meal_id}", headers=admin).json() == {"ok": True}
    assert client.get(f"/api/meals/{meal_id}").status_code == 404


def test_cannot_delete_meal_with_orders(client, admin):
    client.post("/api/orders", headers=admin, json={**ORDER, "items": [{"meal_id": 1, "quantity": 1}]})
    assert client.delete("/api/admin/meals/1", headers=admin).status_code == 409


def test_fulfillment_blocked_for_unpaid_online_order(client, admin):
    body = {**ORDER, "items": [{"meal_id": 1, "quantity": 1}]}
    order_id = client.post("/api/orders", headers=admin, json=body).json()["order_id"]
    response = client.patch(f"/api/admin/orders/{order_id}/status", headers=admin, json={"fulfillment_status": "preparing"})
    assert response.status_code == 409


def test_cod_order_becomes_paid_when_delivered(client, admin, db):
    body = {**ORDER, "payment_method": "cod", "items": [{"meal_id": 1, "quantity": 1}]}
    order_id = client.post("/api/orders", headers=admin, json=body).json()["order_id"]
    url = f"/api/admin/orders/{order_id}/status"
    for step in ["preparing", "cooking", "packed", "delivering", "delivered"]:
        assert client.patch(url, headers=admin, json={"fulfillment_status": step}).status_code == 200
    db.expire_all()
    assert db.get(Order, order_id).status == "paid"


def test_fulfillment_moves_one_step_only(client, admin, db):
    body = {**ORDER, "payment_method": "cod", "items": [{"meal_id": 1, "quantity": 1}]}
    order_id = client.post("/api/orders", headers=admin, json=body).json()["order_id"]
    url = f"/api/admin/orders/{order_id}/status"
    assert client.patch(url, headers=admin, json={"fulfillment_status": "delivered"}).status_code == 409
    assert client.patch(url, headers=admin, json={"fulfillment_status": "preparing"}).status_code == 200
    assert client.patch(url, headers=admin, json={"fulfillment_status": "confirmed"}).status_code == 409
    assert db.query(AuditLog).filter_by(action="order_status_changed").count() == 1


def test_customers_phone_is_masked(client, admin):
    rows = client.get("/api/admin/customers", headers=admin).json()["items"]
    assert next(r for r in rows if r["email"] == "an@t.vn")["phone"] == "098****123"


def test_feedback_status(client, admin):
    feedback = dict(full_name="A", email="a@example.com", subject="Hỏi", message="Tư vấn")
    feedback_id = client.post("/api/feedbacks", json=feedback).json()["feedback_id"]
    assert client.patch(f"/api/admin/feedbacks/{feedback_id}", headers=admin, json={"status": "replied"}).status_code == 200
    assert client.get("/api/admin/feedbacks", headers=admin).json()["items"][0]["status"] == "replied"


def test_ai_off_returns_503(client, admin):
    response = client.post("/api/admin/ai-analyze", headers=admin, json={"preset": "plan_vs_actual"})
    assert response.status_code == 503


def test_admin_lists_are_paginated(client, admin):
    for path in ["/api/admin/subscriptions", "/api/admin/customers", "/api/admin/feedbacks"]:
        body = client.get(path, headers=admin).json()
        assert set(body) == {"items", "total", "page", "page_size"} and len(body["items"]) <= body["page_size"]


def test_expired_active_subscription_is_closed(client, admin, db):
    from datetime import date, timedelta

    from backend.models import Subscription
    today = date.today()
    sub = Subscription(user_id=2, plan_type="gym", duration_days=7, start_date=today - timedelta(days=10),
                       end_date=today - timedelta(days=4), daily_price=195000, total_price=1365000, status="active")
    running = Subscription(user_id=2, plan_type="gym", duration_days=7, start_date=today - timedelta(days=2),
                           end_date=today + timedelta(days=4), daily_price=195000, total_price=1365000, status="active")
    db.add_all([sub, running])
    db.commit()
    client.get("/api/admin/subscriptions", headers=admin)
    db.expire_all()
    assert db.get(Subscription, sub.id).status == "completed"
    assert db.get(Subscription, running.id).status == "active"
