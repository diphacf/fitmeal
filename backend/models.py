"""9 bảng theo docs/IMPLEMENTATION_PLAN.md mục 5. Đổi schema phải báo cả nhóm và sinh lại mock data."""
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from backend.database import Base


class Money(TypeDecorator):
    """Tiền là số nguyên VNĐ: NUMERIC(12,0) trong DB, int trong Python, không dùng float."""

    impl = Numeric(12, 0, asdecimal=False)
    cache_ok = True
    python_type = int

    def process_bind_param(self, value, dialect):
        return None if value is None else int(value)

    def process_result_value(self, value, dialect):
        return None if value is None else int(value)


def check_in(column: str, *values: str) -> CheckConstraint:
    quoted = ",".join(f"'{v}'" for v in values)
    return CheckConstraint(f"{column} IN ({quoted})")


DIETS = ("chay", "man", "gym")
PAYMENT_METHODS = ("momo", "vnpay", "bank_transfer", "cod")
# Thứ tự xử lý đơn theo Mục 5.2 Chương 2
FULFILLMENT_STEPS = ("confirmed", "preparing", "cooking", "packed", "delivering", "delivered")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        check_in("role", "customer", "admin"),
        check_in("segment", "office", "gym", "student", "other"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(Text, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    full_name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text, default="customer", server_default="customer")
    segment: Mapped[str] = mapped_column(Text, default="other", server_default="other")
    # Thể trạng để tính nhu cầu dinh dưỡng; nullable để user cũ vẫn đọc được
    height_cm: Mapped[int | None] = mapped_column(Integer)
    weight_kg: Mapped[float | None] = mapped_column(Float)
    age: Mapped[int | None] = mapped_column(Integer)
    sex: Mapped[str | None] = mapped_column(Text)  # male | female
    activity_level: Mapped[str | None] = mapped_column(Text)  # sedentary | light | moderate | active | very_active
    goal: Mapped[str | None] = mapped_column(Text)  # bulking | cutting | keep_fit
    allergies: Mapped[list | None] = mapped_column(JSON().with_variant(JSONB, "postgresql"))  # khóa dị ứng, NULL = []
    loyalty_points: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    privacy_consent_at: Mapped[datetime | None] = mapped_column(DateTime)
    failed_login_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Meal(Base):
    __tablename__ = "meals"
    __table_args__ = (
        check_in("diet_type", *DIETS),
        check_in("meal_type", "retail", "subscription"),
        CheckConstraint("old_price >= 0"),
        CheckConstraint("new_price >= 0"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    diet_type: Mapped[str] = mapped_column(Text)
    meal_type: Mapped[str] = mapped_column(Text)
    old_price: Mapped[int] = mapped_column(Money)
    new_price: Mapped[int] = mapped_column(Money)
    cogs_estimate: Mapped[int] = mapped_column(Money, default=27000, server_default="27000")
    calories: Mapped[int] = mapped_column(Integer)
    protein_g: Mapped[int] = mapped_column(Integer)
    carbs_g: Mapped[int] = mapped_column(Integer)
    fat_g: Mapped[int] = mapped_column(Integer)
    image_url: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    stock: Mapped[int] = mapped_column(Integer, default=100, server_default="100")
    # Nhóm hiển thị trên chip lọc (Gà, Bò, Cá, Heo, Chay, Salad, Món kèm, Gói); Chay/Mặn/Gym vẫn là diet_type
    category: Mapped[str] = mapped_column(Text, default="Khác", server_default="Khác")
    # [[tên nguyên liệu, gam, kcal], ...]; calories của món bằng tổng cột kcal
    ingredients: Mapped[list | None] = mapped_column(JSON().with_variant(JSONB, "postgresql"))


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        check_in("plan_type", *DIETS),
        CheckConstraint("duration_days IN (7, 14, 30)"),
        check_in("status", "pending", "active", "paused", "completed", "cancelled"),
        check_in("payment_method", *PAYMENT_METHODS),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    plan_type: Mapped[str] = mapped_column(Text)
    duration_days: Mapped[int] = mapped_column(Integer)
    daily_price: Mapped[int] = mapped_column(Money)
    total_price: Mapped[int] = mapped_column(Money)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    delivery_time_slot: Mapped[str | None] = mapped_column(Text, default="07:00-08:00", server_default="07:00-08:00")
    status: Mapped[str] = mapped_column(Text, default="pending", server_default="active")
    payment_method: Mapped[str | None] = mapped_column(Text)
    renewed_from_id: Mapped[int | None] = mapped_column(ForeignKey("subscriptions.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        check_in("order_type", "retail", "subscription"),
        check_in("sales_channel", "website", "grabfood", "shopeefood"),
        check_in("status", "pending", "paid", "cancelled"),
        check_in("fulfillment_status", *FULFILLMENT_STEPS),
        check_in("payment_method", *PAYMENT_METHODS),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    subscription_id: Mapped[int | None] = mapped_column(ForeignKey("subscriptions.id"))
    order_type: Mapped[str] = mapped_column(Text, default="retail", server_default="retail")
    sales_channel: Mapped[str] = mapped_column(Text, default="website", server_default="website")
    total_price: Mapped[int] = mapped_column(Money)  # tiền khách trả = tiền hàng + shipping_fee - discount_amount
    discount_amount: Mapped[int] = mapped_column(Money, default=0, server_default="0")
    coupon_code: Mapped[str | None] = mapped_column(Text)
    shipping_fee: Mapped[int] = mapped_column(Money, default=0, server_default="0")
    platform_fee: Mapped[int] = mapped_column(Money, default=0, server_default="0")  # chi phí, không trừ vào doanh thu
    status: Mapped[str] = mapped_column(Text, default="pending", server_default="pending")
    fulfillment_status: Mapped[str] = mapped_column(Text, default="confirmed", server_default="confirmed")
    payment_method: Mapped[str | None] = mapped_column(Text)
    payment_ref: Mapped[str | None] = mapped_column(Text, unique=True)  # chống xử lý webhook 2 lần
    delivery_address: Mapped[str | None] = mapped_column(Text)
    delivery_time_slot: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    items: Mapped[list["OrderItem"]] = relationship(cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (CheckConstraint("quantity > 0"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    meal_id: Mapped[int | None] = mapped_column(ForeignKey("meals.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[int] = mapped_column(Money)
    unit_cogs: Mapped[int] = mapped_column(Money)
    batch_code: Mapped[str | None] = mapped_column(Text)  # mã lô chế biến, truy xuất khi có sự cố ATTP
    options: Mapped[str | None] = mapped_column(Text)  # sốt, độ cay, ghi chú khách chọn cho món này

    meal: Mapped["Meal | None"] = relationship()


class SubscriptionMenuChange(Base):
    """Đổi món trong gói (Mục 4.3): một dòng cho mỗi bữa khách đổi, bếp đọc khi chuẩn bị ngày đó."""

    __tablename__ = "subscription_menu_changes"
    __table_args__ = (check_in("meal_slot", "sang", "trua", "toi"),
                      UniqueConstraint("subscription_id", "date", "meal_slot"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    subscription_id: Mapped[int] = mapped_column(ForeignKey("subscriptions.id", ondelete="CASCADE"))
    date: Mapped[date] = mapped_column(Date)
    meal_slot: Mapped[str] = mapped_column(Text)
    meal_id: Mapped[int] = mapped_column(ForeignKey("meals.id"))
    portion_scale: Mapped[float] = mapped_column(Float, default=1.0, server_default="1.0")  # 1.2 = 1,2 phần
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5"), CheckConstraint("length(comment) <= 1000"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    meal_id: Mapped[int | None] = mapped_column(ForeignKey("meals.id"))
    rating: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Feedback(Base):
    __tablename__ = "feedbacks"
    __table_args__ = (check_in("status", "new", "replied"), CheckConstraint("length(message) <= 2000"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    subject: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="new", server_default="new")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Coupon(Base):
    __tablename__ = "coupons"
    __table_args__ = (CheckConstraint("discount_percent BETWEEN 1 AND 50"),)

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    discount_percent: Mapped[int] = mapped_column(Integer)
    max_uses: Mapped[int] = mapped_column(Integer, default=100, server_default="100")
    used_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    first_order_only: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(Text)
    detail: Mapped[dict | None] = mapped_column(JSON().with_variant(JSONB, "postgresql"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
