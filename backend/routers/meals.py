from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Text, cast, func, or_, select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Meal, Order, OrderItem, Review
from backend.schemas import CustomTargets, MealOut
from backend.services import nutrition

router = APIRouter()

SortBy = Literal["price_asc", "price_desc", "protein_desc", "calories_asc", "rating_desc", "best_selling"]


def rating_subquery():
    return select(Review.meal_id, func.avg(Review.rating).label("avg_rating")).group_by(Review.meal_id).subquery()


def to_out(meal: Meal, avg_rating) -> MealOut:
    out = MealOut.model_validate(meal)
    out.avg_rating = round(float(avg_rating), 1) if avg_rating is not None else None
    out.fiber_g = nutrition.meal_fiber(meal)
    out.allergens = nutrition.meal_allergens(meal)
    return out


@router.get("", response_model=list[MealOut])
def list_meals(
    q: str | None = Query(default=None, max_length=100),
    diet_type: Literal["chay", "man", "gym"] | None = None,
    meal_type: Literal["retail", "subscription"] | None = None,
    category: str | None = Query(default=None, max_length=40),
    min_cal: int | None = Query(default=None, ge=0),
    max_cal: int | None = Query(default=None, ge=0),
    sort_by: SortBy | None = None,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=12, ge=1, le=60),
    db: Session = Depends(get_db),
):
    ratings = rating_subquery()
    sold = (select(OrderItem.meal_id, func.sum(OrderItem.quantity).label("sold"))
            .join(Order, Order.id == OrderItem.order_id).where(Order.status == "paid")
            .group_by(OrderItem.meal_id).subquery())
    query = (select(Meal, ratings.c.avg_rating)
             .outerjoin(ratings, ratings.c.meal_id == Meal.id).outerjoin(sold, sold.c.meal_id == Meal.id))
    if q:
        pattern = f"%{q}%"
        query = query.where(or_(Meal.name.ilike(pattern), Meal.description.ilike(pattern),
                                cast(Meal.ingredients, Text).ilike(pattern)))
    if diet_type:
        query = query.where(Meal.diet_type == diet_type)
    if meal_type:
        query = query.where(Meal.meal_type == meal_type)
    if category:
        query = query.where(Meal.category == category)
    if min_cal is not None:
        query = query.where(Meal.calories >= min_cal)
    if max_cal is not None:
        query = query.where(Meal.calories <= max_cal)
    order = {
        "price_asc": Meal.new_price.asc(),
        "price_desc": Meal.new_price.desc(),
        "protein_desc": Meal.protein_g.desc(),
        "calories_asc": Meal.calories.asc(),
        "rating_desc": func.coalesce(ratings.c.avg_rating, 0).desc(),
        "best_selling": func.coalesce(sold.c.sold, 0).desc(),
    }
    query = query.order_by(order.get(sort_by, Meal.id.asc()), Meal.id).offset((page - 1) * size).limit(size)
    return [to_out(meal, rating) for meal, rating in db.execute(query)]


@router.get("/{meal_id}", response_model=MealOut)
def get_meal(meal_id: int, db: Session = Depends(get_db)):
    ratings = rating_subquery()
    row = db.execute(select(Meal, ratings.c.avg_rating).outerjoin(ratings, ratings.c.meal_id == Meal.id)
                     .where(Meal.id == meal_id)).first()
    if row is None:
        raise HTTPException(404, "Không tìm thấy món")
    return to_out(*row)


@router.post("/{meal_id}/customize")
def customize_meal(meal_id: int, body: CustomTargets, db: Session = Depends(get_db)):
    """Tính khẩu phần và giá khi khách nhập mục tiêu dinh dưỡng riêng (chỉ món lẻ). Không trả giá vốn."""
    meal = db.get(Meal, meal_id)
    if meal is None or meal.meal_type != "retail":
        raise HTTPException(404, "Không tìm thấy món")
    result = nutrition.customize(meal, body.model_dump())
    result.pop("cogs")
    return result
