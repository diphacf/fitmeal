"""Tuỳ chọn món, mã lô, email xác nhận (#27), tìm khách cùng lô (#28), tìm theo nguyên liệu, thống kê quản trị."""
from backend.models import Meal, Order, OrderItem
from backend.services import mailer
from tests.conftest import ORDER, make_meal


def place(client, headers, items):
    response = client.post("/api/orders", headers=headers, json={**ORDER, "items": items})
    assert response.status_code == 201, response.text
    return response.json()["order_id"]


def test_each_cart_line_keeps_its_options(client, customer, db):
    order_id = place(client, customer, [{"meal_id": 1, "quantity": 1, "options": "Sốt riêng, Cay vừa"},
                                        {"meal_id": 1, "quantity": 2, "options": "Không cay"}])
    items = db.query(OrderItem).filter_by(order_id=order_id).order_by(OrderItem.id).all()
    assert [(i.quantity, i.options) for i in items] == [(1, "Sốt riêng, Cay vừa"), (2, "Không cay")]
    assert db.get(Meal, 1).stock == 47  # tồn kho trừ theo tổng 3 phần
    assert db.get(Order, order_id).total_price == 3 * 70000 + 15000
    assert items[0].batch_code.startswith("B") and items[0].batch_code.endswith("-GYM")
    detail = client.get(f"/api/orders/{order_id}", headers=customer).json()
    assert detail["items"][0]["name"] == "Ức gà" and detail["items"][0]["options"] == "Sốt riêng, Cay vừa"


def test_options_too_long_is_rejected(client, customer):
    response = client.post("/api/orders", headers=customer,
                           json={**ORDER, "items": [{"meal_id": 1, "quantity": 1, "options": "x" * 201}]})
    assert response.status_code == 400


def test_confirmation_email_is_sent_when_smtp_configured(client, customer, monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            pass

        def login(self, user, password):
            pass

        def send_message(self, message):
            sent.append(message)

    monkeypatch.setenv("SMTP_USER", "shop@example.com")
    monkeypatch.setenv("SMTP_APP_PASSWORD", "test-app-password")
    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    order_id = place(client, customer, [{"meal_id": 1, "quantity": 1}])
    assert sent and sent[0]["To"] == "an@t.vn" and f"#{order_id}" in sent[0]["Subject"]
    assert mailer.ANTI_SCAM in sent[0].get_content()


def test_no_smtp_means_no_email_and_no_error(client, customer, monkeypatch):
    monkeypatch.delenv("SMTP_USER", raising=False)
    assert mailer.send_order_confirmation("an@t.vn", 1, 1000, []) is False
    place(client, customer, [{"meal_id": 1, "quantity": 1}])


def test_search_by_ingredient(client, db):
    db.add(make_meal("Cơm cá hồi", "gym", ingredients=[["Cá hồi", 130, 270], ["Măng tây", 80, 16]]))
    db.commit()
    names = [m["name"] for m in client.get("/api/meals", params={"q": "măng tây"}).json()]
    assert names == ["Cơm cá hồi"]


def test_filter_by_category(client, db):
    db.add(make_meal("Trứng luộc", "gym", category="Món kèm"))
    db.commit()
    assert [m["name"] for m in client.get("/api/meals", params={"category": "Món kèm"}).json()] == ["Trứng luộc"]


def test_batch_lookup_for_admin_masks_phone(client, customer, admin, db):
    order_id = place(client, customer, [{"meal_id": 1, "quantity": 1}])
    batch = db.query(OrderItem).filter_by(order_id=order_id).one().batch_code
    rows = client.get(f"/api/admin/batches/{batch}", headers=admin).json()
    assert rows[0]["order_id"] == order_id and rows[0]["phone"] == "098****123"
    assert client.get(f"/api/admin/batches/{batch}", headers=customer).status_code == 403


def test_admin_order_search_and_pages(client, customer, admin):
    first = place(client, customer, [{"meal_id": 1, "quantity": 1}])
    for _ in range(11):
        place(client, customer, [{"meal_id": 2, "quantity": 1}])
    page1 = client.get("/api/admin/orders", headers=admin).json()
    assert page1["total"] == 12 and len(page1["items"]) == 10 and page1["items"][0]["customer"] == "Nguyễn Văn An"
    assert len(client.get("/api/admin/orders?page=2", headers=admin).json()["items"]) == 2
    assert [o["id"] for o in client.get(f"/api/admin/orders?q=%23{first}", headers=admin).json()["items"]] == [first]
    assert client.get("/api/admin/orders?q=Bình", headers=admin).json()["total"] == 0


def test_dashboard_has_charts_data(client, customer, admin, db):
    order_id = place(client, customer, [{"meal_id": 1, "quantity": 2}])
    db.get(Order, order_id).status = "paid"
    db.commit()
    data = client.get("/api/admin/dashboard", headers=admin).json()
    assert data["revenue_today"] == data["revenue_month"] == 140000  # không gồm phí ship
    assert data["top_meals"] == [{"name": "Ức gà", "portions": 2, "revenue": 140000}]
    assert data["revenue_by_channel"] == [{"channel": "website", "revenue": 140000}]
    assert data["orders_today"] == 1 and data["open_orders"] == 1
    month = data["monthly_revenue"][-1]
    assert month["revenue"] == month["retail"] == 140000 and month["subscription"] == 0 and month["orders"] == 1
    assert 0 < month["gross_profit"] < 140000  # doanh thu trừ giá vốn
    assert data["order_status"]["paid"] == 1
    assert data["revenue_by_diet"][0]["revenue"] == 140000


def test_dashboard_plan_targets_follow_table_7_3():
    from backend.routers.admin import planned_revenue_by_month

    plan = planned_revenue_by_month()
    assert plan["2026-01"] == 50_000_000 and len(plan) == 10


def test_old_schema_is_detected_and_reset(db):
    """DB tạo từ bản cũ (thiếu cột) thì khởi động sẽ xóa và nạp lại, tránh lỗi trên Neon/Render."""
    from sqlalchemy import text

    from backend import seed
    from backend.database import engine
    assert seed.schema_outdated() is False
    db.close()
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE order_items DROP COLUMN options"))
    assert seed.schema_outdated() is True


def test_format_vnd_matches_vietnamese_standard():
    from backend.services.pricing import format_vnd
    assert format_vnd(1050000) == "1.050.000 ₫"
    assert format_vnd(0) == "0 ₫"


def test_validation_errors_are_vietnamese(client):
    body = {"email": "x@t.vn", "password": "123", "full_name": "A", "privacy_consent": True}
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 400
    assert response.json()["detail"] == "Mật khẩu: cần ít nhất 8 ký tự"


def test_invalid_email_message_is_vietnamese(client):
    body = {"email": "khong-phai-email", "password": "12345678", "full_name": "A", "privacy_consent": True}
    assert client.post("/api/auth/register", json=body).json()["detail"].startswith("Email: chưa đúng định dạng")
