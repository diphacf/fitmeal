"""Issue #25: hủy đơn pending phải hoàn tồn kho và lượt coupon trong cùng một transaction."""
from datetime import date

from backend.models import Coupon, Meal, Order, Subscription
from tests.conftest import ORDER

CA_HOI = 3  # tồn kho ban đầu 2


def place(client, headers, quantity=2, **extra):
    items = [{"meal_id": CA_HOI, "quantity": quantity}]
    response = client.post("/api/orders", headers=headers, json={**ORDER, "items": items, **extra})
    assert response.status_code == 201, response.text
    return response.json()["order_id"]


def stock(db):
    db.expire_all()
    return db.get(Meal, CA_HOI).stock


def test_cancel_restores_stock(client, customer, db):
    order_id = place(client, customer)
    assert stock(db) == 0
    response = client.post(f"/api/orders/{order_id}/cancel", headers=customer)
    assert response.status_code == 200 and response.json()["status"] == "cancelled"
    assert stock(db) == 2
    assert db.get(Order, order_id).status == "cancelled"


def test_cancel_restores_coupon_use(client, customer, other_customer, db):
    order_id = place(client, customer, quantity=1, coupon_code="SALE10")  # SALE10 chỉ có 1 lượt
    db.expire_all()
    assert db.get(Coupon, "SALE10").used_count == 1
    client.post(f"/api/orders/{order_id}/cancel", headers=customer)
    db.expire_all()
    assert db.get(Coupon, "SALE10").used_count == 0
    # lượt đã được trả lại nên người khác dùng được mã
    assert client.post("/api/orders", headers=other_customer, json={
        **ORDER, "items": [{"meal_id": 1, "quantity": 1}], "coupon_code": "SALE10"}).status_code == 201


def test_cancel_twice_does_not_restore_twice(client, customer, db):
    order_id = place(client, customer)
    assert client.post(f"/api/orders/{order_id}/cancel", headers=customer).status_code == 200
    assert client.post(f"/api/orders/{order_id}/cancel", headers=customer).status_code == 409
    assert stock(db) == 2  # không phải 4


def test_cannot_cancel_paid_order(client, customer, db):
    order_id = place(client, customer)
    order = db.get(Order, order_id)
    order.status = "paid"
    db.commit()
    assert client.post(f"/api/orders/{order_id}/cancel", headers=customer).status_code == 409
    assert stock(db) == 0


def test_cannot_cancel_someone_elses_order(client, customer, other_customer, db):
    order_id = place(client, customer)
    assert client.post(f"/api/orders/{order_id}/cancel", headers=other_customer).status_code == 404
    assert stock(db) == 0
    assert db.get(Order, order_id).status == "pending"


def test_admin_can_cancel(client, customer, admin, db):
    order_id = place(client, customer)
    assert client.post(f"/api/orders/{order_id}/cancel", headers=admin).status_code == 200
    assert stock(db) == 2


def test_cancel_subscription_order_cancels_the_subscription(client, customer, db):
    created = client.post("/api/subscriptions", headers=customer, json=dict(
        plan_type="gym", duration_days=7, start_date=str(date.today()), payment_method="momo",
        delivery_address="12 Lê Lợi, Quận 1")).json()
    assert client.post(f"/api/orders/{created['order_id']}/cancel", headers=customer).status_code == 200
    db.expire_all()
    assert db.get(Subscription, created["subscription_id"]).status == "cancelled"
    assert db.get(Meal, 4).stock == 50  # gói không trừ kho nên không được cộng thêm


def test_cancel_requires_login(client, customer):
    order_id = place(client, customer)
    client.cookies.clear()
    assert client.post(f"/api/orders/{order_id}/cancel").status_code == 401
