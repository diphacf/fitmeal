"""Mọi số tiền tính ở đây, từ giá trong DB. Không bao giờ nhận giá từ client."""
import os
from dataclasses import dataclass, field
from datetime import date, datetime

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend.models import Coupon, Meal, Order, Subscription, User

COD_LIMIT = 200_000  # giả định của nhóm, xem docs/DECISIONS.md (rủi ro R11)
RENEW_BONUS_POINTS = 100  # giả định: thưởng 100 điểm mỗi lần gia hạn, xem docs/DECISIONS.md


def format_vnd(amount: int) -> str:
    """Định dạng tiền như frontend (Intl vi-VN, VND): "1.050.000 ₫". Khoảng trắng không ngắt dòng giữa số và ký hiệu."""
    return f"{amount:,}".replace(",", ".") + " ₫"


def shipping_fee_setting() -> int:
    return int(os.getenv("RETAIL_SHIPPING_FEE", "15000"))


def platform_fee_rate() -> float:
    return float(os.getenv("PLATFORM_FEE_RATE", "0.18"))


@dataclass
class Line:
    """Một dòng giỏ hàng đã định giá ở server (giá chuẩn hoặc giá tinh chỉnh)."""
    meal: Meal
    quantity: int
    unit_price: int
    unit_cogs: int
    options: str | None = None


@dataclass
class Quote:
    lines: list[Line] = field(default_factory=list)
    subtotal: int = 0
    shipping_fee: int = 0
    discount_amount: int = 0
    platform_fee: int = 0
    coupon_code: str | None = None

    @property
    def total_price(self) -> int:
        return self.subtotal + self.shipping_fee - self.discount_amount


def apply_coupon(db: Session, user: User, code: str, subtotal: int) -> int:
    """Kiểm tra mã rồi tăng used_count bằng 1 câu UPDATE có điều kiện, nên 2 đơn đồng thời không vượt max_uses."""
    coupon = db.get(Coupon, code.strip().upper())
    if coupon is None:
        raise HTTPException(400, "Mã giảm giá không tồn tại")
    if coupon.expires_at and coupon.expires_at < datetime.now():
        raise HTTPException(400, "Mã giảm giá đã hết hạn")
    if coupon.first_order_only:
        has_order = db.scalar(select(func.count()).select_from(Order).where(
            Order.user_id == user.id, Order.status != "cancelled"))
        if has_order:
            raise HTTPException(400, "Mã này chỉ dùng cho đơn đầu tiên")
    used = db.execute(update(Coupon).where(Coupon.code == coupon.code, Coupon.used_count < Coupon.max_uses)
                      .values(used_count=Coupon.used_count + 1))
    if used.rowcount == 0:
        raise HTTPException(400, "Mã giảm giá đã hết lượt dùng")
    return subtotal * coupon.discount_percent // 100


def check_cod_allowed(db: Session, user: User, total_price: int) -> None:
    """COD chỉ cho khách đã có đơn paid hoặc đơn nhỏ, tránh bom hàng."""
    if total_price <= COD_LIMIT:
        return
    has_paid = db.scalar(select(func.count()).select_from(Order).where(Order.user_id == user.id, Order.status == "paid"))
    if not has_paid:
        raise HTTPException(400, f"Đơn trên {format_vnd(COD_LIMIT)} của khách mới cần thanh toán trước")


def reserve_retail_items(db: Session, lines: list[Line]) -> Quote:
    """Trừ tồn kho theo món (nhiều dòng cùng món cộng dồn) và tính tiền hàng = tổng giá dòng x số lượng.
    Chạy trong transaction của đơn; lỗi thì rollback cả đơn."""
    quote = Quote(lines=lines, subtotal=sum(line.unit_price * line.quantity for line in lines))
    wanted: dict[int, int] = {}
    for line in lines:
        wanted[line.meal.id] = wanted.get(line.meal.id, 0) + line.quantity
    for meal_id, quantity in wanted.items():
        reserved = db.execute(update(Meal).where(Meal.id == meal_id, Meal.stock >= quantity)
                              .values(stock=Meal.stock - quantity))
        if reserved.rowcount == 0:
            raise HTTPException(409, f"Món '{db.get(Meal, meal_id).name}' không đủ hàng")
    return quote


def price_retail_order(db: Session, user: User, lines: list[Line], channel: str, coupon_code: str | None) -> Quote:
    quote = reserve_retail_items(db, lines)
    if channel == "website":
        quote.shipping_fee = shipping_fee_setting()
    else:
        quote.platform_fee = round(quote.subtotal * platform_fee_rate())
    if coupon_code:
        quote.discount_amount = apply_coupon(db, user, coupon_code, quote.subtotal)
        quote.coupon_code = coupon_code.strip().upper()
    return quote


def mark_paid(db: Session, order: Order, payment_ref: str) -> bool:
    """Chuyển đơn pending sang paid đúng một lần (UPDATE có điều kiện, giống cancel_pending_order).

    Dùng chung cho webhook thanh toán online và COD khi giao xong. Cộng điểm, kích hoạt gói, cộng thưởng gia hạn
    tại đây, nên gia hạn rồi hủy không được điểm. Trả False nếu đơn không còn pending (đã hủy hoặc đã trả)."""
    claimed = db.execute(update(Order).where(Order.id == order.id, Order.status == "pending")
                         .values(status="paid", payment_ref=payment_ref))
    if claimed.rowcount == 0:
        return False
    order.status, order.payment_ref = "paid", payment_ref
    points = order.total_price // 10000
    if order.subscription_id and (sub := db.get(Subscription, order.subscription_id)):
        sub.status = "active"
        if sub.renewed_from_id:
            points += RENEW_BONUS_POINTS
    if order.user_id:
        db.execute(update(User).where(User.id == order.user_id).values(loyalty_points=User.loyalty_points + points))
    return True


def close_finished_subscriptions(db: Session) -> int:
    """Gói đang chạy đã qua ngày kết thúc thì chuyển sang 'completed' (Đã kết thúc). Trả về số gói vừa đóng.

    Gọi khi khởi động và trước các màn hình đọc trạng thái gói, nên không cần job chạy nền.
    ponytail: đóng "lười" theo lượt đọc; cần đúng giờ tuyệt đối thì chuyển sang job Dagster hằng đêm."""
    closed = db.execute(update(Subscription).where(Subscription.status == "active", Subscription.end_date < date.today())
                        .values(status="completed")).rowcount
    if closed:
        db.commit()
    return closed


def cancel_pending_order(db: Session, order: Order) -> None:
    """Hủy đơn pending: hoàn tồn kho, hoàn lượt coupon, hủy gói đi kèm. Tất cả nằm trong transaction của người gọi.

    Đổi trạng thái bằng một câu UPDATE có điều kiện (đang pending); hai yêu cầu hủy cùng lúc thì chỉ một yêu cầu
    thắng, nên không bao giờ hoàn kho hai lần. Webhook thanh toán đến sau cũng bị bỏ qua vì đơn không còn pending."""
    claimed = db.execute(update(Order).where(Order.id == order.id, Order.status == "pending").values(status="cancelled"))
    if claimed.rowcount == 0:
        raise HTTPException(409, "Chỉ hủy được đơn đang chờ thanh toán")
    order.status = "cancelled"
    if order.order_type == "retail":  # đơn gói không trừ kho khi tạo nên không hoàn kho
        for item in order.items:
            if item.meal_id:
                db.execute(update(Meal).where(Meal.id == item.meal_id).values(stock=Meal.stock + item.quantity))
    if order.coupon_code:
        db.execute(update(Coupon).where(Coupon.code == order.coupon_code, Coupon.used_count > 0)
                   .values(used_count=Coupon.used_count - 1))
    if order.subscription_id:
        db.execute(update(Subscription).where(Subscription.id == order.subscription_id, Subscription.status == "pending")
                   .values(status="cancelled"))
