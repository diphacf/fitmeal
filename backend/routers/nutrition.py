from fastapi import APIRouter

from backend.schemas import TargetsIn
from backend.services import nutrition

router = APIRouter()


@router.get("/allergens")
def list_allergens():
    return [{"key": key, "label": label} for key, (label, _) in nutrition.ALLERGENS.items()]


@router.post("/targets")
def calculate_targets(body: TargetsIn):
    """Tính nhu cầu mỗi ngày từ chỉ số cơ thể (không cần đăng nhập, dùng cho xem trước ở form đăng ký)."""
    daily = nutrition.targets(**body.model_dump())
    return {**daily, "slots": nutrition.slot_targets(daily)}
