from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth import get_current_user, user_from_request
from backend.database import get_db
from backend.models import Meal, Order, OrderItem, Subscription, SubscriptionMenuChange, User
from backend.routers.orders import payment_info
from backend.schemas import MenuChangeIn, PlanIn, RenewIn, SubscriptionIn
from backend.services import nutrition, pricing
from backend.services.audit import write_audit

router = APIRouter()

PLAN_LABELS = {"chay": "Chay", "man": "Mặn cân bằng", "gym": "Gym"}


def find_package(db: Session, plan_type: str, duration_days: int) -> Meal:
    """Giá gói lấy từ bảng meals, nên Admin sửa giá ở trang quản trị là có hiệu lực."""
    package = db.scalar(select(Meal).where(Meal.meal_type == "subscription", Meal.diet_type == plan_type,
                                           Meal.name == f"Gói {PLAN_LABELS[plan_type]} {duration_days} ngày"))
    if package is None:
        raise HTTPException(404, "Không tìm thấy gói ăn")
    return package


def get_own_subscription(db: Session, subscription_id: int, user: User) -> Subscription:
    """Không phải chủ gói thì trả 404, không lộ việc gói đó có tồn tại."""
    sub = db.get(Subscription, subscription_id)
    if sub is None or sub.user_id != user.id:
        raise HTTPException(404, "Không tìm thấy gói ăn")
    return sub


SLOTS = ("sang", "trua", "toi")
DIET_NAMES = {"chay": "Chay", "man": "Mặn", "gym": "Gym"}


def diet_meals(db: Session, plan_type: str, user: User | None) -> list[Meal]:
    """Món lẻ cùng chế độ ăn dùng để dựng thực đơn gói, đã bỏ món khách dị ứng."""
    meals = db.scalars(select(Meal).where(Meal.meal_type == "retail", Meal.diet_type == plan_type,
                                          Meal.category != "Món kèm").order_by(Meal.id)).all()
    return [m for m in meals if user is None or not nutrition.allergen_conflict(m, user)]


def portion_scale(meal: Meal, kcal: float) -> float:
    """Khẩu phần so với suất chuẩn, làm tròn 0,05 (bếp đọc cột này)."""
    return round(round(nutrition.clamp(kcal / meal.calories, 0.5, 2.5) / 0.05) * 0.05, 2)


def build_plan(db: Session, user: User, plan_type: str, duration_days: int, start_date: date) -> dict:
    """Thực đơn từng bữa và giá gói theo lượng nguyên liệu cần cho thể trạng của khách (docs/DECISIONS.md).
    Chưa ghi gì vào DB."""
    daily = nutrition.require_targets(user)
    package = find_package(db, plan_type, duration_days)
    meals = diet_meals(db, plan_type, user)
    if not meals:
        raise HTTPException(409, f"Chưa có món {DIET_NAMES[plan_type]} nào phù hợp với danh sách dị ứng của bạn")
    daily_price, cogs, menu = nutrition.plan_price(package, meals, daily, duration_days)
    days = []
    for d, day in enumerate(menu):
        slots = []
        for slot, meal, fit in day:
            n = fit["nutrition"]
            slots.append({
                "meal_slot": slot, "meal_id": meal.id, "name": meal.name, "image_url": meal.image_url,
                "portion_scale": portion_scale(meal, n["calories"]), "calories": n["calories"],
                "protein_g": n["protein_g"], "carbs_g": n["carbs_g"], "fiber_g": n["fiber_g"], "fat_g": n["fat_g"],
                "ingredients": [{"label": g["label"], "grams": g["grams"]} for g in fit["groups"]]})
        totals = {k: round(sum(x[k] for x in slots), 1) for k in ("calories", "protein_g", "carbs_g", "fiber_g", "fat_g")}
        days.append({"date": (start_date + timedelta(days=d)).isoformat(), "slots": slots, "totals": totals})
    return {
        "plan_type": plan_type, "duration_days": duration_days, "start_date": start_date.isoformat(),
        "end_date": (start_date + timedelta(days=duration_days - 1)).isoformat(), "targets": daily,
        "excluded_allergens": nutrition.allergy_labels(user.allergies), "days": days, "daily_price": daily_price,
        "total_price": daily_price * duration_days, "standard_daily_price": package.new_price // duration_days,
        "note": f"Lượng nguyên liệu mỗi bữa tính theo nhu cầu {daily['calories']} kcal mỗi ngày của bạn; "
                "giá gói tăng hoặc giảm theo lượng nguyên liệu đó.",
        "cogs": cogs,  # nội bộ, router không trả ra client
        "package": package,
    }


def plan_quotes(db: Session, user: User | None) -> list[dict]:
    """Giá 9 gói cho trang Gói định kỳ: theo thể trạng tài khoản nếu đã có chỉ số, không thì theo thể trạng mẫu."""
    daily = nutrition.profile_targets(user) if user else None
    packages = db.scalars(select(Meal).where(Meal.meal_type == "subscription").order_by(Meal.id)).all()
    meals = {plan: diet_meals(db, plan, user) for plan in PLAN_LABELS}
    quotes = []
    for package in packages:
        days = int(package.name.split()[-2])
        standard = package.new_price // days
        daily_price = standard
        if daily and meals[package.diet_type]:
            daily_price = nutrition.plan_price(package, meals[package.diet_type], daily, days)[0]
        quotes.append({"meal_id": package.id, "plan_type": package.diet_type, "duration_days": days,
                       "standard_daily_price": standard, "daily_price": daily_price,
                       "total_price": daily_price * days, "personal": daily is not None})
    return quotes


def public_plan(plan: dict) -> dict:
    return {k: v for k, v in plan.items() if k not in ("cogs", "package")}


def new_subscription(
    db: Session, user: User, plan_type: str, duration_days: int, start_date: date, delivery_time_slot: str,
    payment_method: str, delivery_address: str, renewed_from_id: int | None = None,
) -> tuple[Subscription, Order]:
    """Tạo gói pending kèm đơn của gói và từng bữa trong thực đơn (dùng chung cho đăng ký mới và gia hạn).
    Giá tính lại ở server theo hồ sơ khách. Người gọi tự commit."""
    plan = build_plan(db, user, plan_type, duration_days, start_date)
    package = plan["package"]
    if payment_method == "cod":
        pricing.check_cod_allowed(db, user, plan["total_price"])
    sub = Subscription(
        user_id=user.id, plan_type=plan_type, duration_days=duration_days,
        daily_price=plan["daily_price"], total_price=plan["total_price"], start_date=start_date,
        end_date=start_date + timedelta(days=duration_days - 1), delivery_time_slot=delivery_time_slot,
        status="pending", payment_method=payment_method, renewed_from_id=renewed_from_id,
    )
    db.add(sub)
    db.flush()
    db.add_all(SubscriptionMenuChange(subscription_id=sub.id, date=date.fromisoformat(day["date"]),
                                      meal_slot=s["meal_slot"], meal_id=s["meal_id"], portion_scale=s["portion_scale"])
               for day in plan["days"] for s in day["slots"])
    # Mỗi gói có một đơn: doanh thu Subscription đi qua order_items như đơn lẻ, nên Bảng 7.3 chỉ cần một quy ước
    order = Order(
        user_id=user.id, subscription_id=sub.id, order_type="subscription", total_price=plan["total_price"],
        payment_method=payment_method, delivery_address=delivery_address, delivery_time_slot=delivery_time_slot,
        items=[OrderItem(meal_id=package.id, quantity=1, unit_price=plan["total_price"], unit_cogs=plan["cogs"])],
    )
    db.add(order)
    return sub, order


def sub_out(sub: Subscription) -> dict:
    return {"id": sub.id, "plan_type": sub.plan_type, "duration_days": sub.duration_days, "daily_price": sub.daily_price,
            "total_price": sub.total_price, "start_date": sub.start_date, "end_date": sub.end_date,
            "delivery_time_slot": sub.delivery_time_slot, "status": sub.status, "payment_method": sub.payment_method,
            "renewed_from_id": sub.renewed_from_id}


@router.get("/quotes")
def quotes(request: Request, db: Session = Depends(get_db)):
    """Không bắt đăng nhập: khách vãng lai nhận giá theo thể trạng mẫu của từng gói."""
    return {"targets": None if (user := user_from_request(request, db)) is None else nutrition.profile_targets(user),
            "quotes": plan_quotes(db, user)}


@router.post("/preview")
def preview_subscription(body: PlanIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Xem trước thực đơn và giá gói theo thể trạng; chưa tạo gì."""
    if body.start_date < date.today():
        raise HTTPException(400, "Ngày bắt đầu không được ở quá khứ")
    return public_plan(build_plan(db, user, body.plan_type, body.duration_days, body.start_date))


@router.post("", status_code=201)
def create_subscription(body: SubscriptionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.start_date < date.today():
        raise HTTPException(400, "Ngày bắt đầu không được ở quá khứ")
    sub, order = new_subscription(db, user, body.plan_type, body.duration_days, body.start_date, body.delivery_time_slot,
                                  body.payment_method, body.delivery_address)
    db.commit()
    return {"subscription_id": sub.id, "order_id": order.id, "total_price": sub.total_price, "daily_price": sub.daily_price,
            "status": sub.status, **payment_info(order.id, order.total_price, body.payment_method)}


@router.get("")
def list_subscriptions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pricing.close_finished_subscriptions(db)
    subs = db.scalars(select(Subscription).where(Subscription.user_id == user.id).order_by(Subscription.id.desc()))
    return [sub_out(s) for s in subs]


@router.patch("/{subscription_id}/menu")
def change_menu(subscription_id: int, body: MenuChangeIn, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    """Đổi món một bữa trong gói (Mục 4.3): chỉ món lẻ cùng diet_type, còn hàng, trong thời hạn gói, chưa qua ngày."""
    sub = get_own_subscription(db, subscription_id, user)
    if sub.status not in ("pending", "active"):
        raise HTTPException(409, "Chỉ đổi món được khi gói đang chạy hoặc chờ thanh toán")
    if not (max(sub.start_date, date.today()) <= body.date <= sub.end_date):
        raise HTTPException(400, "Ngày đổi món phải nằm trong thời hạn gói và chưa qua")
    meal = db.get(Meal, body.new_meal_id)
    if meal is None or meal.meal_type != "retail":
        raise HTTPException(404, "Không tìm thấy món")
    if meal.diet_type != sub.plan_type:
        raise HTTPException(400, "Chỉ đổi sang món cùng chế độ ăn của gói")
    nutrition.reject_allergen(meal, user)
    if meal.stock <= 0:
        raise HTTPException(409, f"Món '{meal.name}' đang hết hàng")
    change = db.scalar(select(SubscriptionMenuChange).where(
        SubscriptionMenuChange.subscription_id == sub.id, SubscriptionMenuChange.date == body.date,
        SubscriptionMenuChange.meal_slot == body.meal_slot))
    if change is None:
        change = SubscriptionMenuChange(subscription_id=sub.id, date=body.date, meal_slot=body.meal_slot)
        db.add(change)
    change.meal_id = meal.id
    db.commit()
    return {"ok": True, "date": change.date, "meal_slot": change.meal_slot, "meal_id": meal.id, "meal_name": meal.name}


@router.get("/{subscription_id}/menu")
def list_menu_changes(subscription_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sub = get_own_subscription(db, subscription_id, user)
    rows = db.execute(select(SubscriptionMenuChange, Meal.name).join(Meal, Meal.id == SubscriptionMenuChange.meal_id)
                      .where(SubscriptionMenuChange.subscription_id == sub.id)
                      .order_by(SubscriptionMenuChange.date, SubscriptionMenuChange.meal_slot)).all()
    return [{"date": c.date, "meal_slot": c.meal_slot, "meal_id": c.meal_id, "meal_name": name,
             "portion_scale": c.portion_scale} for c, name in rows]


@router.post("/{subscription_id}/renew", status_code=201)
def renew(subscription_id: int, body: RenewIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Gia hạn: gói mới nối tiếp ngay sau gói cũ, có renewed_from_id, kèm một đơn mới chờ thanh toán.
    Điểm thưởng gia hạn cộng khi đơn được thanh toán (pricing.mark_paid), không cộng lúc yêu cầu."""
    pricing.close_finished_subscriptions(db)
    old = get_own_subscription(db, subscription_id, user)
    if old.status not in ("active", "completed"):
        raise HTTPException(409, "Chỉ gia hạn được gói đang chạy hoặc đã kết thúc")
    already = db.scalar(select(func.count()).select_from(Subscription).where(
        Subscription.renewed_from_id == old.id, Subscription.status != "cancelled"))
    if already:
        raise HTTPException(409, "Gói này đã được gia hạn")
    old_order = db.scalar(select(Order).where(Order.subscription_id == old.id).order_by(Order.id))
    address = (old_order.delivery_address if old_order else None) or user.address
    if not address:
        raise HTTPException(400, "Chưa có địa chỉ giao hàng, hãy cập nhật hồ sơ trước khi gia hạn")
    start = max(old.end_date + timedelta(days=1), date.today())  # gói cũ đã hết từ lâu thì bắt đầu từ hôm nay
    sub, order = new_subscription(db, user, old.plan_type, body.duration_days, start, old.delivery_time_slot or "07:00-08:00",
                                  body.payment_method, address, renewed_from_id=old.id)
    write_audit(db, "subscription_renewed", user.id, {"from": old.id, "bonus_points": pricing.RENEW_BONUS_POINTS})
    db.commit()
    return {"subscription_id": sub.id, "order_id": order.id, "renewed_from_id": old.id, "start_date": sub.start_date,
            "end_date": sub.end_date, "total_price": sub.total_price, "status": sub.status,
            "bonus_points": pricing.RENEW_BONUS_POINTS, **payment_info(order.id, order.total_price, body.payment_method)}
