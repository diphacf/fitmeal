"""Thanh toán mô phỏng: QR theo từng đơn và webhook có chữ ký HMAC. Không thu tiền thật."""
import hashlib
import hmac
import json
import os
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.models import Order, User
from backend.services import pricing, qr_service

router = APIRouter()
WEBHOOK_SECRET = os.getenv("PAYMENT_WEBHOOK_SECRET") or secrets.token_urlsafe(32)


def sign(raw_body: bytes) -> str:
    return hmac.new(WEBHOOK_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()


@router.get("/{order_id}/qr.png")
def order_qr(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if order is None or (order.user_id != user.id and user.role != "admin"):
        raise HTTPException(404, "Không tìm thấy đơn")
    return Response(qr_service.qr_png(order.id, order.total_price, order.payment_method or "qr"), media_type="image/png")


@router.post("/webhook")
async def payment_webhook(request: Request, x_signature: str = Header(default=""), db: Session = Depends(get_db)):
    """Payload: {"order_id", "payment_ref", "amount", "status": "paid"}. Ký HMAC-SHA256 trên nguyên body."""
    raw_body = await request.body()
    if not hmac.compare_digest(sign(raw_body), x_signature):
        raise HTTPException(401, "Sai chữ ký")
    try:
        payload = json.loads(raw_body)
        order_id, payment_ref, amount = int(payload["order_id"]), str(payload["payment_ref"]), int(payload["amount"])
    except (ValueError, KeyError, TypeError):
        raise HTTPException(400, "Payload không hợp lệ")
    if db.scalar(select(Order.id).where(Order.payment_ref == payment_ref)):
        return {"ok": True, "duplicate": True}  # cổng thanh toán gửi lại: bỏ qua, không xử lý lần 2
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(404, "Không tìm thấy đơn")
    if amount != order.total_price:
        raise HTTPException(400, "Số tiền không khớp đơn")
    if payload.get("status") != "paid" or not pricing.mark_paid(db, order, payment_ref):
        db.rollback()
        return {"ok": True, "ignored": True}
    try:
        db.commit()
    except IntegrityError:  # hai webhook cùng payment_ref đến cùng lúc: bản thứ hai đụng unique, coi như trùng
        db.rollback()
        return {"ok": True, "duplicate": True}
    return {"ok": True}
