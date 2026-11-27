from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.models import Meal, Order, OrderItem, Review, User
from backend.schemas import ReviewIn

router = APIRouter()


def review_out(review: Review, full_name: str) -> dict:
    # Chỉ lộ tên gọi, không lộ họ tên đầy đủ hay email của khách (rủi ro R1)
    names = (full_name or "").split()
    return {"id": review.id, "rating": review.rating, "comment": review.comment, "created_at": review.created_at,
            "author": names[-1] if names else "Khách"}


@router.get("/{meal_id}/reviews")
def list_reviews(meal_id: int, db: Session = Depends(get_db)):
    rows = db.execute(select(Review, User.full_name).join(User, User.id == Review.user_id)
                      .where(Review.meal_id == meal_id).order_by(Review.id.desc()).limit(50)).all()
    avg = db.scalar(select(func.avg(Review.rating)).where(Review.meal_id == meal_id))
    return {"avg_rating": round(float(avg), 1) if avg is not None else None,
            "reviews": [review_out(review, name) for review, name in rows]}


def has_paid_item(db: Session, user_id: int, meal_id: int) -> bool:
    """Khách đã mua món này khi có order_item của món nằm trong đơn paid của chính khách."""
    return bool(db.scalar(select(func.count()).select_from(OrderItem).join(Order, Order.id == OrderItem.order_id)
                          .where(Order.user_id == user_id, Order.status == "paid", OrderItem.meal_id == meal_id)))


@router.post("/{meal_id}/reviews", status_code=201)
def create_review(meal_id: int, body: ReviewIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if db.get(Meal, meal_id) is None:
        raise HTTPException(404, "Không tìm thấy món")
    if not has_paid_item(db, user.id, meal_id):
        raise HTTPException(403, "Chỉ khách đã mua món này (đơn đã thanh toán) mới được đánh giá")
    review = Review(user_id=user.id, meal_id=meal_id, rating=body.rating, comment=body.comment)
    db.add(review)
    db.commit()
    return review_out(review, user.full_name)
