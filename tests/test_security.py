"""Tự động hóa checklist ở docs/RISK_AND_SECURITY.md mục 4 (phần website)."""
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

import pytest

from backend.models import AuditLog, Coupon, Order, User
from tests.conftest import ORDER, give_paid_order

ADMIN_ROUTES = [
    ("get", "/api/admin/dashboard"), ("get", "/api/admin/meals"), ("post", "/api/admin/meals"), ("get", "/api/admin/orders"),
    ("get", "/api/admin/subscriptions"), ("get", "/api/admin/customers"), ("get", "/api/admin/feedbacks"),
    ("post", "/api/admin/ai-analyze"),
]


def make_order(client, headers, **extra):
    return client.post("/api/orders", headers=headers, json={**ORDER, "items": [{"meal_id": 1, "quantity": 1}], **extra}).json()


def signed_webhook(client, payload, secret="test-webhook-secret"):
    raw = json.dumps(payload).encode()
    signature = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return client.post("/api/payments/webhook", content=raw, headers={"X-Signature": signature})


@pytest.mark.parametrize("method,path", ADMIN_ROUTES)
def test_admin_api_requires_admin(client, customer, method, path):
    extra = {"json": {}} if method == "post" else {}
    assert getattr(client, method)(path, headers=customer, **extra).status_code == 403
    client.cookies.clear()
    assert getattr(client, method)(path).status_code == 401


def test_denied_admin_access_is_audited(client, customer, db):
    client.get("/api/admin/dashboard", headers=customer)
    assert db.query(AuditLog).filter_by(action="admin_access_denied").count() == 1


def test_admin_page_blocked_on_server(client, customer):
    assert client.get("/admin", follow_redirects=False).headers["location"].startswith("/login")
    client.cookies.set("access_token", customer["Authorization"][7:])
    response = client.get("/admin", follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"] == "/"


def test_admin_page_for_admin(client, admin):
    client.cookies.set("access_token", admin["Authorization"][7:])
    assert client.get("/admin").status_code == 200


def test_cannot_read_other_customers_order(client, customer, other_customer):
    order_id = make_order(client, customer)["order_id"]
    assert client.get(f"/api/orders/{order_id}", headers=other_customer).status_code == 404
    assert client.get(f"/api/payments/{order_id}/qr.png", headers=other_customer).status_code == 404
    assert client.get(f"/api/orders/{order_id}", headers=customer).status_code == 200
    assert client.get("/api/orders", headers=other_customer).json() == []


def test_qr_is_png_for_owner(client, customer):
    order_id = make_order(client, customer)["order_id"]
    response = client.get(f"/api/payments/{order_id}/qr.png", headers=customer)
    assert response.headers["content-type"] == "image/png"


def test_comment_is_stored_as_text(client, customer, db):
    give_paid_order(db, 2, 1)
    attack = "<script>alert(1)</script>"
    client.post("/api/meals/1/reviews", headers=customer, json={"rating": 5, "comment": attack})
    assert client.get("/api/meals/1/reviews").json()["reviews"][0]["comment"] == attack


def test_lock_after_five_failures(client, db):
    bad = {"email": "an@t.vn", "password": "sai"}
    for _ in range(5):
        assert client.post("/api/auth/login", json=bad).status_code == 401
    good = {"email": "an@t.vn", "password": "Password123"}
    assert client.post("/api/auth/login", json=good).status_code == 429
    assert db.query(AuditLog).filter_by(action="login_failed").count() == 5


def test_expired_token_is_rejected(client, db):
    from jose import jwt

    from backend.auth import ALGORITHM, SECRET_KEY
    token = jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(hours=2)}, SECRET_KEY, algorithm=ALGORITHM)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_webhook_wrong_signature(client, customer, db):
    order = make_order(client, customer)
    payload = {"order_id": order["order_id"], "payment_ref": "R1", "amount": order["total_price"], "status": "paid"}
    assert signed_webhook(client, payload, secret="sai").status_code == 401
    assert db.get(Order, order["order_id"]).status == "pending"


def test_webhook_marks_paid_exactly_once(client, customer, db):
    order = make_order(client, customer)
    payload = {"order_id": order["order_id"], "payment_ref": "R1", "amount": order["total_price"], "status": "paid"}
    assert signed_webhook(client, payload).json() == {"ok": True}
    assert signed_webhook(client, payload).json()["duplicate"] is True
    db.expire_all()
    assert db.get(Order, order["order_id"]).status == "paid"
    assert db.get(User, 2).loyalty_points == order["total_price"] // 10000  # chỉ cộng điểm 1 lần


def test_webhook_rejects_wrong_amount(client, customer):
    order = make_order(client, customer)
    payload = {"order_id": order["order_id"], "payment_ref": "R2", "amount": 1000, "status": "paid"}
    assert signed_webhook(client, payload).status_code == 400


def test_expired_coupon(client, customer, db):
    db.add(Coupon(code="OLD", discount_percent=10, expires_at=datetime(2020, 1, 1)))
    db.commit()
    response = client.post("/api/orders", headers=customer,
                           json={**ORDER, "items": [{"meal_id": 1, "quantity": 1}], "coupon_code": "OLD"})
    assert response.status_code == 400


def test_security_headers(client):
    headers = client.get("/health").headers
    assert headers["x-content-type-options"] == "nosniff" and headers["x-frame-options"] == "DENY"
