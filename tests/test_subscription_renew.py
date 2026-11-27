"""Issue #23: POST /api/subscriptions/{id}/renew."""
from datetime import date, timedelta

from backend.models import Order, OrderItem, Subscription, User
from backend.services.pricing import RENEW_BONUS_POINTS

AN = 2  # id người dùng "an" theo conftest
BODY = {"duration_days": 7, "payment_method": "momo"}


def make_sub(db, user_id=AN, status="active", ended_days_ago=-3, address="12 Lê Lợi, Quận 1"):
    """Gói Gym 7 ngày kết thúc cách hôm nay `-ended_days_ago` ngày (âm = còn 3 ngày nữa mới hết)."""
    end = date.today() - timedelta(days=ended_days_ago)
    sub = Subscription(user_id=user_id, plan_type="gym", duration_days=7, daily_price=195000, total_price=1365000,
                       start_date=end - timedelta(days=6), end_date=end, status=status, payment_method="momo")
    db.add(sub)
    db.flush()
    db.add(Order(user_id=user_id, subscription_id=sub.id, order_type="subscription", total_price=1365000, status="paid",
                 payment_method="momo", delivery_address=address))
    db.commit()
    return sub


def renew(client, headers, sub_id, **body):
    return client.post(f"/api/subscriptions/{sub_id}/renew", headers=headers, json={**BODY, **body})


def test_renew_creates_linked_subscription_and_order(client, customer, db):
    old = make_sub(db)
    response = renew(client, customer, old.id)
    assert response.status_code == 201, response.text
    body = response.json()
    new = db.get(Subscription, body["subscription_id"])
    assert new.renewed_from_id == old.id and new.status == "pending"
    assert new.start_date == old.end_date + timedelta(days=1)  # nối tiếp ngay sau gói cũ
    assert new.total_price == 1365000 and new.plan_type == "gym"  # giá lấy từ bảng meals, không từ client
    order = db.get(Order, body["order_id"])
    assert order.order_type == "subscription" and order.subscription_id == new.id and order.status == "pending"
    assert order.delivery_address == "12 Lê Lợi, Quận 1"  # lấy từ đơn của gói cũ
    assert db.query(OrderItem).filter_by(order_id=order.id).one().unit_price == 1365000
    assert body["qr_url"].endswith("/qr.png")


def test_renew_points_are_granted_only_when_paid(client, customer, db):
    from backend.services.pricing import mark_paid
    old = make_sub(db)
    body = renew(client, customer, old.id).json()
    db.expire_all()
    assert db.get(User, AN).loyalty_points == 0  # yêu cầu gia hạn chưa được điểm
    order = db.get(Order, body["order_id"])
    assert mark_paid(db, order, "R-RENEW") and not mark_paid(db, order, "R-RENEW-2")
    db.commit()
    db.expire_all()
    assert db.get(User, AN).loyalty_points == RENEW_BONUS_POINTS + order.total_price // 10000
    assert db.get(Subscription, body["subscription_id"]).status == "active"


def test_renew_then_cancel_gives_no_points(client, customer, db):
    old = make_sub(db)
    order_id = renew(client, customer, old.id).json()["order_id"]
    assert client.post(f"/api/orders/{order_id}/cancel", headers=customer).status_code == 200
    assert renew(client, customer, old.id).status_code == 201  # gói hủy thì được gia hạn lại
    db.expire_all()
    assert db.get(User, AN).loyalty_points == 0


def test_renew_of_long_expired_subscription_starts_today(client, customer, db):
    old = make_sub(db, status="completed", ended_days_ago=40)
    body = renew(client, customer, old.id).json()
    assert db.get(Subscription, body["subscription_id"]).start_date == date.today()


def test_not_the_owner_gets_404(client, other_customer, db):
    old = make_sub(db)
    assert renew(client, other_customer, old.id).status_code == 404
    assert db.query(Subscription).count() == 1  # không tạo thêm gói nào


def test_unknown_subscription_is_404(client, customer):
    assert renew(client, customer, 999).status_code == 404


def test_pending_subscription_cannot_be_renewed(client, customer, db):
    assert renew(client, customer, make_sub(db, status="pending").id).status_code == 409


def test_cannot_renew_twice(client, customer, db):
    old = make_sub(db)
    assert renew(client, customer, old.id).status_code == 201
    assert renew(client, customer, old.id).status_code == 409



def test_renew_without_any_address_is_rejected(client, customer, db):
    old = make_sub(db, address=None)
    assert renew(client, customer, old.id).status_code == 400


def test_renew_with_unavailable_package_or_bad_duration(client, customer, db):
    old = make_sub(db)
    assert renew(client, customer, old.id, duration_days=14).status_code == 404  # fixture chỉ có gói 7 ngày
    assert renew(client, customer, old.id, duration_days=10).status_code == 400


def test_renew_requires_login(client, customer, db):
    old = make_sub(db)
    client.cookies.clear()
    assert client.post(f"/api/subscriptions/{old.id}/renew", json=BODY).status_code == 401
