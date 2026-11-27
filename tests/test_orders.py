from datetime import date, timedelta

from backend.models import Meal, Order, OrderItem, Subscription
from tests.conftest import ORDER


def post_order(client, headers, items, **extra):
    return client.post("/api/orders", headers=headers, json={**ORDER, "items": items, **extra})


def test_order_total_is_computed_by_server(client, customer):
    body = post_order(client, customer, [{"meal_id": 1, "quantity": 2}]).json()
    assert (body["subtotal"], body["shipping_fee"], body["total_price"]) == (140000, 15000, 155000)
    assert body["status"] == "pending" and body["qr_url"].endswith("/qr.png")


def test_client_price_is_ignored(client, customer):
    body = post_order(client, customer, [{"meal_id": 1, "quantity": 1, "unit_price": 1}], total_price=1).json()
    assert body["total_price"] == 85000


def test_order_writes_items_and_reduces_stock(client, customer, db):
    post_order(client, customer, [{"meal_id": 3, "quantity": 2}])
    assert db.get(Meal, 3).stock == 0
    item = db.query(OrderItem).one()
    assert (item.quantity, item.unit_price) == (2, 75000)


def test_out_of_stock_rolls_back_everything(client, customer, db):
    response = post_order(client, customer, [{"meal_id": 1, "quantity": 1}, {"meal_id": 3, "quantity": 5}])
    assert response.status_code == 409
    db.expire_all()
    assert db.get(Meal, 1).stock == 50 and db.query(Order).count() == 0


def test_empty_cart_and_bad_quantity(client, customer):
    assert post_order(client, customer, []).status_code == 400
    assert post_order(client, customer, [{"meal_id": 1, "quantity": 0}]).status_code == 400
    assert post_order(client, customer, [{"meal_id": 1, "quantity": -1}]).status_code == 400


def test_unknown_meal(client, customer):
    assert post_order(client, customer, [{"meal_id": 999, "quantity": 1}]).status_code == 404


def test_coupon_discount_and_max_uses(client, customer, other_customer):
    assert post_order(client, customer, [{"meal_id": 1, "quantity": 1}], coupon_code="sale10").json()["discount_amount"] == 7000
    assert post_order(client, other_customer, [{"meal_id": 1, "quantity": 1}], coupon_code="SALE10").status_code == 400


def test_first_order_coupon(client, customer):
    assert post_order(client, customer, [{"meal_id": 1, "quantity": 1}], coupon_code="FIRST20").status_code == 201
    assert post_order(client, customer, [{"meal_id": 1, "quantity": 1}], coupon_code="FIRST20").status_code == 400


def test_customer_cannot_claim_platform_channel_to_skip_shipping(client, customer):
    body = post_order(client, customer, [{"meal_id": 1, "quantity": 1}], sales_channel="grabfood").json()
    assert body["shipping_fee"] == 15000


def test_admin_platform_order_has_platform_fee_and_no_shipping(client, admin, db):
    body = post_order(client, admin, [{"meal_id": 1, "quantity": 1}], sales_channel="grabfood").json()
    assert body["shipping_fee"] == 0
    assert db.get(Order, body["order_id"]).platform_fee == 12600


def test_cod_limit_for_new_customer(client, customer):
    big = [{"meal_id": 1, "quantity": 3}]
    assert post_order(client, customer, big, payment_method="cod").status_code == 400
    assert post_order(client, customer, [{"meal_id": 1, "quantity": 1}], payment_method="cod").status_code == 201


def test_bank_transfer_returns_transfer_info(client, customer):
    body = post_order(client, customer, [{"meal_id": 1, "quantity": 1}], payment_method="bank_transfer").json()
    assert body["transfer_info"]["content"] == f"FITMEAL{body['order_id']}"


def test_subscription_price_from_server(client, customer, db):
    body = client.post("/api/subscriptions", headers=customer, json=dict(
        plan_type="gym", duration_days=7, start_date=str(date.today()), payment_method="momo",
        delivery_address="12 Lê Lợi, Quận 1")).json()
    assert body["total_price"] == 1365000
    sub = db.get(Subscription, body["subscription_id"])
    assert sub.daily_price == 195000 and sub.end_date == date.today() + timedelta(days=6)
    assert db.get(Order, body["order_id"]).order_type == "subscription"


def test_subscription_rejects_past_date_and_bad_duration(client, customer):
    body = dict(plan_type="gym", duration_days=7, start_date=str(date.today() - timedelta(days=1)),
                payment_method="momo", delivery_address="12 Lê Lợi, Quận 1")
    assert client.post("/api/subscriptions", headers=customer, json=body).status_code == 400
    assert client.post("/api/subscriptions", headers=customer,
                       json={**body, "start_date": str(date.today()), "duration_days": 10}).status_code == 400
