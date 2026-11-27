from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Feedback
from backend.schemas import FeedbackIn

router = APIRouter()


@router.post("", status_code=201)
def create_feedback(body: FeedbackIn, db: Session = Depends(get_db)):
    feedback = Feedback(**body.model_dump())
    db.add(feedback)
    db.commit()
    return {"ok": True, "feedback_id": feedback.id}
