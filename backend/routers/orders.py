from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.models import Meal, Order, OrderItem, User
from backend.schemas import CartItem, OrderIn
from backend.services import mailer, nutrition, pricing, qr_service
from backend.services.audit import write_audit

router = APIRouter()


def payment_info(order_id: int, total: int, method: str) -> dict:
    if method in ("momo", "vnpay"):
        return {"qr_url": f"/api/payments/{order_id}/qr.png"}
    if method == "bank_transfer":
        return {"transfer_info": qr_service.transfer_info(order_id, total)}
    return {}


def order_out(order: Order) -> dict:
    return {
        "id": order.id, "order_type": order.order_type, "sales_channel": order.sales_channel,
        "total_price": order.total_price, "discount_amount": order.discount_amount, "shipping_fee": order.shipping_fee,
        "status": order.status, "fulfillment_status": order.fulfillment_status, "payment_method": order.payment_method,
        "delivery_address": order.delivery_address, "delivery_time_slot": order.delivery_time_slot,
        "created_at": order.created_at,
        "items": [{"meal_id": i.meal_id, "name": i.meal.name if i.meal else None, "quantity": i.quantity,
                   "unit_price": i.unit_price, "options": i.options} for i in order.items],
    }


def price_line(db: Session, user: User, item: CartItem) -> pricing.Line:
    """Giá một dòng giỏ: chuẩn từ DB, hoặc tinh chỉnh do server tính lại. Chặn món khách dị ứng."""
    meal = db.get(Meal, item.meal_id)
    if meal is None or meal.meal_type != "retail":
        raise HTTPException(404, f"Không tìm thấy món {item.meal_id}")
    nutrition.reject_allergen(meal, user)
    if item.custom is None:
        return pricing.Line(meal, item.quantity, meal.new_price, meal.cogs_estimate, item.options)
    result = nutrition.customize(meal, item.custom.model_dump())
    options = ", ".join(filter(None, [item.options, result["summary"]]))
    return pricing.Line(meal, item.quantity, result["price"], result["cogs"], options)


@router.post("", status_code=201)
def create_order(body: OrderIn, background: BackgroundTasks, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    if body.order_type != "retail":
        raise HTTPException(400, "Gói định kỳ đặt qua /api/subscriptions")
    # Khách không được tự khai đơn app giao đồ ăn để né phí ship; chỉ Admin nhập đơn từ nền tảng
    channel = body.sales_channel if user.role == "admin" else "website"
    lines = [price_line(db, user, item) for item in body.items]
    quote = pricing.price_retail_order(db, user, lines, channel, body.coupon_code)
    if body.payment_method == "cod":
        pricing.check_cod_allowed(db, user, quote.total_price)
    batch_day = datetime.now().strftime("%y%m%d")
    order = Order(
        user_id=user.id, order_type="retail", sales_channel=channel, total_price=quote.total_price,
        discount_amount=quote.discount_amount, coupon_code=quote.coupon_code, shipping_fee=quote.shipping_fee,
        platform_fee=quote.platform_fee, payment_method=body.payment_method, delivery_address=body.delivery_address,
        delivery_time_slot=body.delivery_time_slot,
        # Một dòng cho mỗi món trong giỏ để giữ tuỳ chọn riêng (sốt, độ cay); giá luôn do server tính
        items=[OrderItem(meal_id=line.meal.id, quantity=line.quantity, unit_price=line.unit_price,
                         unit_cogs=line.unit_cogs, options=line.options,
                         batch_code=f"B{batch_day}-{line.meal.diet_type.upper()}")
               for line in lines],
    )
    db.add(order)
    db.commit()  # tồn kho, coupon, đơn và dòng đơn nằm chung transaction này; lỗi trước đó thì không gì được lưu
    mail_lines = [f"{line.meal.name} x{line.quantity}" + (f" ({line.options})" if line.options else "") for line in lines]
    background.add_task(mailer.send_order_confirmation, user.email, order.id, order.total_price, mail_lines)
    return {"order_id": order.id, "subtotal": quote.subtotal, "shipping_fee": quote.shipping_fee,
            "discount_amount": quote.discount_amount, "total_price": order.total_price, "status": order.status,
            **payment_info(order.id, order.total_price, body.payment_method)}


@router.get("")
def list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    orders = db.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.id.desc()).limit(50))
    return [order_out(o) for o in orders]


@router.get("/{order_id}")
def get_order(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if order is None or (order.user_id != user.id and user.role != "admin"):
        raise HTTPException(404, "Không tìm thấy đơn")
    return order_out(order)


@router.post("/{order_id}/cancel")
def cancel_order(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Khách (hoặc Admin) hủy đơn đang chờ thanh toán. Không phải chủ đơn -> 404."""
    order = db.get(Order, order_id)
    if order is None or (order.user_id != user.id and user.role != "admin"):
        raise HTTPException(404, "Không tìm thấy đơn")
    pricing.cancel_pending_order(db, order)
    write_audit(db, "order_cancelled", user.id, {"order_id": order.id})
    db.commit()
    return {"order_id": order.id, "status": order.status}
