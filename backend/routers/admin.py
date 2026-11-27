import csv
import os
from collections import defaultdict
from datetime import date, datetime
from functools import cache
from pathlib import Path as FilePath

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.auth import require_admin
from backend.database import get_db
from backend.models import FULFILLMENT_STEPS, Feedback, Meal, Order, OrderItem, Review, Subscription, User
from backend.routers.orders import order_out
from backend.routers.subscriptions import sub_out
from backend.schemas import AiAnalyzeIn, FeedbackStatusIn, FulfillmentIn, MealIn
from backend.services import pricing
from backend.services.audit import write_audit

# Chặn ở cấp router: thêm route mới vào đây là tự có kiểm tra quyền Admin
router = APIRouter(dependencies=[Depends(require_admin)])

AI_OFF_MESSAGE = "Tính năng AI chỉ chạy ở bản demo trên máy nhóm"


def mask_phone(phone: str | None) -> str | None:
    return f"{phone[:3]}****{phone[-3:]}" if phone and len(phone) >= 7 else phone


def get_or_404(db: Session, model, row_id):
    row = db.get(model, row_id)
    if row is None:
        raise HTTPException(404, "Không tìm thấy")
    return row


PLAN_CSV = FilePath(__file__).resolve().parents[2] / "mock_data" / "plan_monthly_targets.csv"


@cache
def planned_revenue_by_month() -> dict[str, int]:
    """Bảng 7.3: tháng 1..10 của kế hoạch ứng với 01..10/2026 trong mock data.
    ponytail: ghép cứng năm 2026 theo mock data; khi có dữ liệu thật thì lưu kế hoạch vào DB kèm tháng dương lịch."""
    if not PLAN_CSV.exists():
        return {}
    with PLAN_CSV.open(encoding="utf-8") as f:
        return {f"2026-{int(r['month']):02d}": int(r["planned_revenue"]) for r in csv.DictReader(f) if int(r["month"]) > 0}


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    pricing.close_finished_subscriptions(db)
    def count(model, *where) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*where))

    today = datetime.combine(date.today(), datetime.min.time())
    # Doanh thu = quantity × unit_price của đơn paid. ponytail: gom theo đơn rồi cộng trong Python vì chỉ vài nghìn đơn;
    # khi lên hàng trăm nghìn đơn thì chuyển sang GROUP BY theo tháng trong SQL.
    paid = db.execute(select(Order.created_at, Order.sales_channel, Order.order_type,
                             func.sum(OrderItem.quantity * OrderItem.unit_price),
                             func.sum(OrderItem.quantity * OrderItem.unit_cogs))
                      .join(OrderItem, OrderItem.order_id == Order.id).where(Order.status == "paid")
                      .group_by(Order.id, Order.created_at, Order.sales_channel, Order.order_type)).all()
    monthly: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    by_channel: dict[str, int] = defaultdict(int)
    for created_at, channel, order_type, revenue, cogs in paid:
        row = monthly[created_at.strftime("%Y-%m")]
        row["revenue"] += int(revenue)
        row[order_type] += int(revenue)
        row["gross_profit"] += int(revenue) - int(cogs or 0)
        row["orders"] += 1
        by_channel[channel] += int(revenue)
    plan = planned_revenue_by_month()
    by_diet = db.execute(select(Meal.diet_type, func.sum(OrderItem.quantity * OrderItem.unit_price))
                         .join(OrderItem, OrderItem.meal_id == Meal.id).join(Order, Order.id == OrderItem.order_id)
                         .where(Order.status == "paid").group_by(Meal.diet_type)).all()
    top_meals = db.execute(select(Meal.name, func.sum(OrderItem.quantity).label("portions"),
                                  func.sum(OrderItem.quantity * OrderItem.unit_price))
                           .join(OrderItem, OrderItem.meal_id == Meal.id).join(Order, Order.id == OrderItem.order_id)
                           .where(Order.status == "paid", Meal.meal_type == "retail")
                           .group_by(Meal.name).order_by(func.sum(OrderItem.quantity).desc()).limit(8)).all()
    low_stock = db.scalars(select(Meal).where(Meal.meal_type == "retail", Meal.stock < 10).order_by(Meal.stock)).all()
    order_status = db.execute(select(Order.status, func.count()).group_by(Order.status)).all()
    subs = db.execute(select(Subscription.plan_type, Subscription.status, Subscription.renewed_from_id.is_not(None),
                             func.count(), func.sum(Subscription.daily_price))
                      .group_by(Subscription.plan_type, Subscription.status,
                                Subscription.renewed_from_id.is_not(None))).all()
    # Giá chuẩn/ngày = giá gói 7 ngày chia 7 (giá cá nhân hóa dao động quanh mức này)
    standard = {m.diet_type: m.new_price // 7 for m in db.scalars(
        select(Meal).where(Meal.meal_type == "subscription", Meal.name.like("% 7 ngày")))}
    plans: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for plan_type, status, renewed, n, price_sum in subs:
        if status in ("active", "completed"):  # gói đã thanh toán
            plans[plan_type]["paid"] += n
            plans[plan_type]["renewed"] += n if renewed else 0
            plans[plan_type]["price_sum"] += int(price_sum or 0)
        plans[plan_type]["active"] += n if status == "active" else 0
    months = sorted(monthly)[-12:]
    return {
        "revenue": sum(m["revenue"] for m in monthly.values()),
        "revenue_today": sum(int(r) for created_at, _, _, r, _ in paid if created_at >= today),
        "revenue_month": monthly[today.strftime("%Y-%m")]["revenue"] if today.strftime("%Y-%m") in monthly else 0,
        "orders_today": count(Order, Order.created_at >= today, Order.status != "cancelled"),
        "open_orders": count(Order, Order.status != "cancelled", Order.fulfillment_status != "delivered"),
        "paid_orders": len(paid),
        "pending_orders": count(Order, Order.status == "pending"),
        "customers": count(User, User.role == "customer"),
        "active_subscriptions": count(Subscription, Subscription.status == "active"),
        "new_feedbacks": count(Feedback, Feedback.status == "new"),
        "monthly_revenue": [{"month": m, "revenue": monthly[m]["revenue"], "subscription": monthly[m]["subscription"],
                             "retail": monthly[m]["retail"], "gross_profit": monthly[m]["gross_profit"],
                             "orders": monthly[m]["orders"], "planned": plan.get(m)} for m in months],
        "revenue_by_channel": sorted(({"channel": c, "revenue": v} for c, v in by_channel.items()),
                                     key=lambda row: -row["revenue"]),
        "revenue_by_diet": [{"diet": d, "revenue": int(v)} for d, v in sorted(by_diet, key=lambda r: -r[1])],
        "order_status": {status: n for status, n in order_status},
        "subscriptions_by_plan": [{"plan": k, "active": v["active"], "paid": v["paid"],
                                   "renewal_rate_pct": round(100 * v["renewed"] / v["paid"], 1) if v["paid"] else 0,
                                   "avg_daily_price": round(v["price_sum"] / v["paid"]) if v["paid"] else 0,
                                   "standard_daily_price": standard.get(k, 0)}
                                  for k, v in sorted(plans.items())],
        "top_meals": [{"name": name, "portions": int(portions), "revenue": int(revenue)}
                      for name, portions, revenue in top_meals],
        "low_stock": [{"id": m.id, "name": m.name, "stock": m.stock} for m in low_stock],
    }


@router.get("/meals")
def admin_meals(db: Session = Depends(get_db)):
    return db.scalars(select(Meal).order_by(Meal.id)).all()


@router.post("/meals", status_code=201)
def create_meal(body: MealIn, db: Session = Depends(get_db)):
    meal = Meal(**body.model_dump())
    db.add(meal)
    db.commit()
    return meal


@router.put("/meals/{meal_id}")
def update_meal(meal_id: int, body: MealIn, db: Session = Depends(get_db)):
    meal = get_or_404(db, Meal, meal_id)
    for key, value in body.model_dump().items():
        setattr(meal, key, value)
    db.commit()
    return meal


@router.delete("/meals/{meal_id}")
def delete_meal(meal_id: int, db: Session = Depends(get_db)):
    meal = get_or_404(db, Meal, meal_id)
    used = (db.scalar(select(func.count()).select_from(OrderItem).where(OrderItem.meal_id == meal_id))
            or db.scalar(select(func.count()).select_from(Review).where(Review.meal_id == meal_id)))
    if used:
        raise HTTPException(409, "Món đã có đơn hàng hoặc đánh giá, chỉ nên đặt tồn kho về 0")
    db.delete(meal)
    db.commit()
    return {"ok": True}


ORDER_PAGE_SIZE = 10
LIST_PAGE_SIZE = 20


def paginate(db: Session, query, page: int, size: int, to_dict) -> dict:
    """Một kiểu trả về cho mọi danh sách có phân trang trong Admin: {items, total, page, page_size}."""
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.offset((page - 1) * size).limit(size)).all()
    return {"items": [to_dict(*row) for row in rows], "total": total, "page": page, "page_size": size}


@router.get("/orders")
def admin_orders(q: str | None = Query(default=None, max_length=60),
                 status: str | None = Query(default=None, max_length=20),
                 fulfillment_status: str | None = Query(default=None, max_length=20),
                 page: int = Query(default=1, ge=1), db: Session = Depends(get_db)):
    """Tìm theo mã đơn hoặc tên khách, lọc theo trạng thái thanh toán/xử lý, 10 đơn mỗi trang."""
    query = select(Order, User.full_name).outerjoin(User, User.id == Order.user_id)
    if q:
        conditions = [User.full_name.ilike(f"%{q.strip()}%")]
        if q.strip().lstrip("#").isdigit():
            conditions.append(Order.id == int(q.strip().lstrip("#")))
        query = query.where(or_(*conditions))
    if status:
        query = query.where(Order.status == status)
    if fulfillment_status:
        query = query.where(Order.fulfillment_status == fulfillment_status)
    return paginate(db, query.order_by(Order.id.desc()), page, ORDER_PAGE_SIZE,
                    lambda order, name: {**order_out(order), "customer": name})


@router.get("/batches/{batch_code}")
def batch_customers(batch_code: str = Path(max_length=40), db: Session = Depends(get_db)):
    """Truy xuất khách đã nhận món của một lô chế biến khi có sự cố an toàn thực phẩm (rủi ro R5)."""
    rows = db.execute(select(OrderItem, Order, User, Meal.name).join(Order, Order.id == OrderItem.order_id)
                      .outerjoin(User, User.id == Order.user_id).outerjoin(Meal, Meal.id == OrderItem.meal_id)
                      .where(OrderItem.batch_code == batch_code, Order.status != "cancelled")
                      .order_by(Order.id)).all()
    return [{"order_id": order.id, "customer": user.full_name if user else None,
             "phone": mask_phone(user.phone) if user else None, "meal": meal_name, "quantity": item.quantity,
             "status": order.status, "fulfillment_status": order.fulfillment_status, "created_at": order.created_at}
            for item, order, user, meal_name in rows]


@router.patch("/orders/{order_id}/status")
def update_order_status(order_id: int, body: FulfillmentIn, admin: User = Depends(require_admin),
                        db: Session = Depends(get_db)):
    order = get_or_404(db, Order, order_id)
    if order.status == "cancelled" or (order.status == "pending" and order.payment_method != "cod"):
        raise HTTPException(409, "Đơn đã hủy hoặc chưa thanh toán, chưa thể xử lý")
    current = FULFILLMENT_STEPS.index(order.fulfillment_status)
    if FULFILLMENT_STEPS.index(body.fulfillment_status) != current + 1:
        raise HTTPException(409, "Chỉ được chuyển sang bước kế tiếp")
    order.fulfillment_status = body.fulfillment_status
    if body.fulfillment_status == "delivered" and order.payment_method == "cod":
        pricing.mark_paid(db, order, f"COD-{order.id}")  # COD: shipper thu tiền khi giao, đơn tính doanh thu từ đây
    write_audit(db, "order_status_changed", admin.id, {"order_id": order.id, "to": body.fulfillment_status})
    db.commit()
    return {"order_id": order.id, "fulfillment_status": order.fulfillment_status, "status": order.status}


@router.get("/subscriptions")
def admin_subscriptions(page: int = Query(default=1, ge=1), db: Session = Depends(get_db)):
    pricing.close_finished_subscriptions(db)
    return paginate(db, select(Subscription).order_by(Subscription.id.desc()), page, LIST_PAGE_SIZE, sub_out)


@router.get("/customers")
def admin_customers(page: int = Query(default=1, ge=1), db: Session = Depends(get_db)):
    return paginate(db, select(User).where(User.role == "customer").order_by(User.id), page, LIST_PAGE_SIZE,
                    lambda u: {"id": u.id, "full_name": u.full_name, "email": u.email, "phone": mask_phone(u.phone),
                               "segment": u.segment, "loyalty_points": u.loyalty_points})


@router.get("/feedbacks")
def admin_feedbacks(page: int = Query(default=1, ge=1), db: Session = Depends(get_db)):
    return paginate(db, select(Feedback).order_by(Feedback.id.desc()), page, LIST_PAGE_SIZE,
                    lambda f: {"id": f.id, "full_name": f.full_name, "email": f.email, "phone": mask_phone(f.phone),
                               "subject": f.subject, "message": f.message, "status": f.status, "created_at": f.created_at})


@router.patch("/feedbacks/{feedback_id}")
def update_feedback(feedback_id: int, body: FeedbackStatusIn, db: Session = Depends(get_db)):
    feedback = get_or_404(db, Feedback, feedback_id)
    feedback.status = body.status
    db.commit()
    return {"id": feedback.id, "status": feedback.status}


@router.post("/ai-analyze")
def ai_analyze(body: AiAnalyzeIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    mode = os.getenv("AI_MODE", "tools")
    if mode == "off":
        raise HTTPException(503, AI_OFF_MESSAGE)
    if mode == "claude":
        # Import trong hàm để bản Render (không cài duckdb) vẫn khởi động được
        from data_platform.mcp_server.ai_client import PRESET_PROMPTS, ask_claude_and_report
        prompt = body.prompt or PRESET_PROMPTS.get(body.preset or "", "")
        result = ask_claude_and_report(prompt, body.send_email, body.admin_email)
        write_audit(db, "ai_claude_asked", admin.id, {"preset": body.preset, "tools": result["tools_used"]})
        db.commit()
        return result
    from data_platform.mcp_server import server as tools

    presets = {
        "plan_vs_actual": tools.compare_plan_vs_actual,
        "financial_overview": tools.get_fitmeal_financial_overview,
        "subscription_metrics": tools.get_subscription_metrics,
        "kitchen_prep": tools.forecast_central_kitchen_prep,
        "product_performance": tools.get_product_performance,
    }
    if body.preset not in presets:
        raise HTTPException(400, "Chế độ miễn phí chỉ hỗ trợ các câu hỏi có sẵn")
    try:
        result = presets[body.preset]()
    except FileNotFoundError as error:
        raise HTTPException(503, str(error))
    email_status = None
    if body.send_email:
        # Email luôn theo mẫu báo cáo insight của Data Analyst (tóm tắt, điểm chính, biểu đồ, đề xuất)
        try:
            from data_platform.dashboard.data import load_marts
            from data_platform.dashboard.insight_report import send_insight_report
        except ImportError:  # bản Render không cài pandas/matplotlib và chặn cổng SMTP
            email_status = "Bản trên Render không gửi email báo cáo; hãy dùng bản chạy trên máy nhóm"
        else:
            marts = load_marts()
            email_status = send_insight_report(marts, (1, int(marts["fct_monthly_financials"].month.max())),
                                               body.admin_email or "")
            write_audit(db, "report_emailed", admin.id, {"preset": body.preset, "result": email_status})
            db.commit()
    return {"mode": "tools", "result": result, "email_sent_status": email_status}
