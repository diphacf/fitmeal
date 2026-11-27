"""Dữ liệu vào/ra của API. Giới hạn độ dài và khoảng giá trị đặt ở đây (rủi ro R7)."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, computed_field, field_validator

from backend.services import nutrition

Diet = Literal["chay", "man", "gym"]
PaymentMethod = Literal["momo", "vnpay", "bank_transfer", "cod"]
Duration = Literal[7, 14, 30]
TimeSlot = Literal["07:00-08:00", "11:00-12:00", "17:00-18:00"]


Sex = Literal["male", "female"]
Activity = Literal["sedentary", "light", "moderate", "active", "very_active"]
Goal = Literal["bulking", "cutting", "keep_fit"]


class TargetsIn(BaseModel):
    """6 chỉ số cơ thể đủ để tính nhu cầu dinh dưỡng."""
    height_cm: int = Field(ge=120, le=220)
    weight_kg: float = Field(ge=30, le=250)
    age: int = Field(ge=14, le=90)
    sex: Sex
    activity_level: Activity
    goal: Goal


class ProfileIn(TargetsIn):
    allergies: list[str] = Field(default_factory=list, max_length=9)

    @field_validator("allergies")
    @classmethod
    def known_allergens(cls, keys: list[str]) -> list[str]:
        if any(k not in nutrition.ALLERGENS for k in keys):
            raise ValueError("Dị ứng: có mục không hợp lệ")
        return list(dict.fromkeys(keys))  # bỏ trùng, giữ thứ tự


class AccountIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=20)
    address: str | None = Field(default=None, max_length=300)
    segment: Literal["office", "gym", "student", "other"] = "other"
    privacy_consent: bool

    @field_validator("privacy_consent")
    @classmethod
    def must_consent(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("Cần đồng ý chính sách quyền riêng tư")
        return value


class RegisterIn(ProfileIn, AccountIn):
    """Tài khoản trước, thể trạng sau, để lỗi nhập báo theo thứ tự trên form."""


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=72)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    phone: str | None
    address: str | None
    role: str
    segment: str
    loyalty_points: int
    height_cm: int | None = None
    weight_kg: float | None = None
    age: int | None = None
    sex: str | None = None
    activity_level: str | None = None
    goal: str | None = None
    allergies: list[str] = []

    @field_validator("allergies", mode="before")
    @classmethod
    def null_is_empty(cls, value):
        return value or []

    @computed_field
    @property
    def nutrition_targets(self) -> dict | None:
        return nutrition.profile_targets(self)

    @computed_field
    @property
    def allergy_labels(self) -> list[str]:
        return nutrition.allergy_labels(self.allergies)


class MealOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    diet_type: str
    meal_type: str
    old_price: int
    new_price: int
    calories: int
    protein_g: int
    carbs_g: int
    fat_g: int
    image_url: str
    description: str | None
    stock: int
    category: str
    ingredients: list | None = None
    avg_rating: float | None = None
    fiber_g: float = 0  # ước tính từ nguyên liệu
    allergens: list[str] = []


class MealIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    diet_type: Diet
    meal_type: Literal["retail", "subscription"] = "retail"
    old_price: int = Field(ge=0)
    new_price: int = Field(ge=0)
    cogs_estimate: int = Field(default=27000, ge=0)
    calories: int = Field(ge=0)
    protein_g: int = Field(ge=0)
    carbs_g: int = Field(ge=0)
    fat_g: int = Field(ge=0)
    image_url: str = Field(min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=1000)
    stock: int = Field(default=100, ge=0)
    category: str = Field(default="Khác", min_length=1, max_length=40)
    ingredients: list[tuple[str, int, int]] | None = Field(default=None, max_length=30)


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=1, max_length=1000)


class FeedbackIn(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=20)
    subject: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=2000)


class CustomTargets(BaseModel):
    calories: int = Field(ge=200, le=1500)
    protein_g: int = Field(ge=0, le=150)
    carbs_g: int = Field(ge=0, le=250)
    fiber_g: int = Field(ge=0, le=40)
    fat_g: int = Field(ge=0, le=80)


class CartItem(BaseModel):
    meal_id: int
    quantity: int = Field(gt=0, le=50)
    custom: CustomTargets | None = None  # tinh chỉnh khẩu phần; giá do server tính lại
    options: str | None = Field(default=None, max_length=200)  # sốt, độ cay, ghi chú


class OrderIn(BaseModel):
    # Không có trường giá: server tự tính, gửi kèm giá cũng bị bỏ qua
    order_type: Literal["retail", "subscription"] = "retail"
    sales_channel: Literal["website", "grabfood", "shopeefood"] = "website"
    payment_method: PaymentMethod
    items: list[CartItem] = Field(min_length=1, max_length=30)
    delivery_address: str = Field(min_length=5, max_length=300)
    delivery_time_slot: TimeSlot
    coupon_code: str | None = Field(default=None, max_length=30)


class PlanIn(BaseModel):
    plan_type: Diet
    duration_days: Duration
    start_date: date


class SubscriptionIn(PlanIn):
    delivery_time_slot: TimeSlot = "07:00-08:00"
    payment_method: PaymentMethod
    delivery_address: str = Field(min_length=5, max_length=300)


class MenuChangeIn(BaseModel):
    date: date
    meal_slot: Literal["sang", "trua", "toi"]
    new_meal_id: int


class RenewIn(BaseModel):
    duration_days: Duration
    payment_method: PaymentMethod


class FulfillmentIn(BaseModel):
    fulfillment_status: Literal["confirmed", "preparing", "cooking", "packed", "delivering", "delivered"]


class FeedbackStatusIn(BaseModel):
    status: Literal["new", "replied"]


class AiAnalyzeIn(BaseModel):
    preset: str | None = Field(default=None, max_length=50)
    prompt: str | None = Field(default=None, max_length=2000)
    send_email: bool = False
    admin_email: str = Field(default="", max_length=254)
