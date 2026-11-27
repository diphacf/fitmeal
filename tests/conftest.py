import os
import tempfile
from pathlib import Path

# Phải đặt trước khi import backend: test luôn chạy trên SQLite tạm, không đụng DB thật
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp) / 'test.db'}"
os.environ["JWT_SECRET_KEY"] = "test-secret"
os.environ["PAYMENT_WEBHOOK_SECRET"] = "test-webhook-secret"
os.environ["AI_MODE"] = "off"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.auth import hash_password  # noqa: E402
from backend.database import Base, SessionLocal, engine  # noqa: E402
from backend.main import app  # noqa: E402
from backend.models import Coupon, Meal, Order, OrderItem, User  # noqa: E402

PASSWORD = "Password123"
PW_HASH = hash_password(PASSWORD)
# Nam 70 kg, 175 cm, 25 tuổi, vận động vừa, giữ dáng: 2.590 kcal mỗi ngày
PROFILE = dict(height_cm=175, weight_kg=70, age=25, sex="male", activity_level="moderate", goal="keep_fit")


def make_meal(name, diet="gym", price=65000, stock=50, meal_type="retail", **extra):
    fields = dict(calories=500, protein_g=30, carbs_g=50, fat_g=10)
    return Meal(name=name, diet_type=diet, meal_type=meal_type, old_price=price + 15000, new_price=price, stock=stock,
                image_url="/x.jpg", description=f"Món {name}", **{**fields, **extra})


@pytest.fixture(autouse=True)
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        session.add_all([
            User(email="admin@t.vn", password_hash=PW_HASH, full_name="Quản Trị", role="admin"),
            User(email="an@t.vn", password_hash=PW_HASH, full_name="Nguyễn Văn An", phone="0981234123", **PROFILE),
            User(email="binh@t.vn", password_hash=PW_HASH, full_name="Trần Bình", **PROFILE),
            make_meal("Ức gà", "gym", 70000, protein_g=42),
            make_meal("Đậu hũ", "chay", 55000, calories=400),
            make_meal("Cá hồi", "man", 75000, stock=2),
            make_meal("Gói Gym 7 ngày", "gym", 1365000, meal_type="subscription", calories=2590),
            Coupon(code="SALE10", discount_percent=10, max_uses=1),
            Coupon(code="FIRST20", discount_percent=20, first_order_only=True),
        ])
        session.commit()
        yield session


@pytest.fixture
def client():
    return TestClient(app)


def login(client, email):
    """Trả về header Bearer; xóa cookie để mỗi lần gọi chỉ đại diện cho đúng token truyền vào."""
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    client.cookies.clear()
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def customer(client):
    return login(client, "an@t.vn")


@pytest.fixture
def other_customer(client):
    return login(client, "binh@t.vn")


@pytest.fixture
def admin(client):
    return login(client, "admin@t.vn")


ORDER = dict(payment_method="momo", delivery_address="12 Lê Lợi, Quận 1", delivery_time_slot="11:00-12:00")


def give_paid_order(db, user_id, meal_id):
    """Cho khách một đơn đã thanh toán có món này: điều kiện để được đánh giá món (Issue #24)."""
    db.add(Order(user_id=user_id, status="paid", total_price=70000, payment_method="momo",
                 items=[OrderItem(meal_id=meal_id, quantity=1, unit_price=70000, unit_cogs=27000)]))
    db.commit()
