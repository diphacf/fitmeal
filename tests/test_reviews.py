"""Issue #24: chỉ khách đã mua món (có order_item trong đơn paid) mới được đánh giá món đó."""
from tests.conftest import give_paid_order

REVIEW = {"rating": 5, "comment": "Rất ngon"}
AN, BINH = 2, 3  # id người dùng theo conftest: 1 admin, 2 an, 3 binh


def test_buyer_with_paid_order_can_review(client, customer, db):
    give_paid_order(db, AN, 1)
    assert client.post("/api/meals/1/reviews", headers=customer, json=REVIEW).status_code == 201


def test_user_who_never_bought_is_rejected(client, customer):
    assert client.post("/api/meals/1/reviews", headers=customer, json=REVIEW).status_code == 403


def test_pending_order_does_not_count(client, customer):
    order = client.post("/api/orders", headers=customer, json=dict(
        payment_method="momo", delivery_address="12 Lê Lợi, Quận 1", delivery_time_slot="11:00-12:00",
        items=[{"meal_id": 1, "quantity": 1}]))
    assert order.status_code == 201  # đơn mới tạo còn pending, chưa thanh toán
    assert client.post("/api/meals/1/reviews", headers=customer, json=REVIEW).status_code == 403


def test_paid_order_of_another_meal_does_not_count(client, customer, db):
    give_paid_order(db, AN, 2)  # mua Đậu hũ, đánh giá Ức gà
    assert client.post("/api/meals/1/reviews", headers=customer, json=REVIEW).status_code == 403


def test_someone_elses_paid_order_does_not_count(client, customer, db):
    give_paid_order(db, BINH, 1)  # Bình mua, An không mua
    assert client.post("/api/meals/1/reviews", headers=customer, json=REVIEW).status_code == 403


def test_unknown_meal_is_404(client, customer):
    assert client.post("/api/meals/999/reviews", headers=customer, json=REVIEW).status_code == 404


def test_review_requires_login(client):
    assert client.post("/api/meals/1/reviews", json=REVIEW).status_code == 401
