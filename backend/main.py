from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.database import SessionLocal
from backend.routers import admin, auth, feedbacks, meals, nutrition, orders, pages, payments, reviews, subscriptions
from backend.routers.pages import WEB_DIR
from backend.seed import seed_if_empty
from backend.services.pricing import close_finished_subscriptions


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_if_empty()  # DB mới tạo thì tự nạp mock data, chạy lần đầu không cần lệnh nào khác
    with SessionLocal() as db:  # đóng các gói đã hết hạn trong lúc server tắt
        close_finished_subscriptions(db)
    yield


app = FastAPI(title="FITMEAL E-Commerce & AI Admin API", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


FIELD_LABELS = {  # tên ô nhập người dùng nhìn thấy trên form
    "email": "Email", "password": "Mật khẩu", "full_name": "Họ tên", "phone": "Số điện thoại", "address": "Địa chỉ",
    "delivery_address": "Địa chỉ giao", "subject": "Chủ đề", "message": "Nội dung", "comment": "Nhận xét",
    "rating": "Điểm đánh giá", "quantity": "Số lượng", "items": "Giỏ hàng", "coupon_code": "Mã giảm giá",
    "start_date": "Ngày bắt đầu", "name": "Tên món", "new_price": "Giá mới", "old_price": "Giá cũ", "stock": "Tồn kho",
    "options": "Ghi chú món", "privacy_consent": "Đồng ý chính sách",
    "height_cm": "Chiều cao", "weight_kg": "Cân nặng", "age": "Tuổi", "sex": "Giới tính",
    "activity_level": "Mức vận động", "goal": "Mục tiêu", "allergies": "Dị ứng", "calories": "Calo",
    "protein_g": "Đạm", "carbs_g": "Tinh bột", "fiber_g": "Xơ", "fat_g": "Béo", "plan_type": "Loại gói",
    "duration_days": "Kỳ hạn",
}


def validation_text(error: dict) -> str:
    """Đổi lỗi Pydantic (tiếng Anh, tên trường kỹ thuật) thành một câu tiếng Việt người dùng đọc được."""
    field = next((FIELD_LABELS[p] for p in reversed(error["loc"]) if p in FIELD_LABELS), "Thông tin nhập")
    ctx, kind = error.get("ctx") or {}, error["type"]
    if kind == "missing":
        return f"{field}: chưa nhập"
    if kind == "string_too_short":
        return f"{field}: cần ít nhất {ctx.get('min_length')} ký tự" if ctx.get("min_length", 0) > 1 else f"{field}: chưa nhập"
    if kind in ("string_too_long", "too_long"):
        return f"{field}: dài quá giới hạn {ctx.get('max_length')}"
    if kind == "too_short":
        return f"{field}: chưa có mục nào"
    if kind == "value_error" and "email" in error["loc"]:  # thông báo của thư viện email-validator là tiếng Anh
        return "Email: chưa đúng định dạng (ví dụ ten@gmail.com)"
    if kind == "value_error":  # ValueError tự viết trong schemas.py, đã là tiếng Việt
        return str(ctx.get("error", error["msg"]))
    return f"{field}: giá trị chưa hợp lệ"


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    return JSONResponse(status_code=400, content=jsonable_encoder({"detail": validation_text(error.errors()[0])}))


app.include_router(auth.router, prefix="/api/auth", tags=["Auth"])
app.include_router(meals.router, prefix="/api/meals", tags=["Meals"])
app.include_router(reviews.router, prefix="/api/meals", tags=["Reviews"])
app.include_router(nutrition.router, prefix="/api/nutrition", tags=["Nutrition"])
app.include_router(orders.router, prefix="/api/orders", tags=["Orders"])
app.include_router(subscriptions.router, prefix="/api/subscriptions", tags=["Subscriptions"])
app.include_router(feedbacks.router, prefix="/api/feedbacks", tags=["Feedbacks"])
app.include_router(payments.router, prefix="/api/payments", tags=["Payments"])
app.include_router(admin.router, prefix="/api/admin", tags=["Admin & MCP"])
app.include_router(pages.router)


@app.get("/health")
def health():
    return {"ok": True}
