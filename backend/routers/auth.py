import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.auth import (
    COOKIE_NAME,
    JWT_EXPIRE_MINUTES,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from backend.database import get_db
from backend.models import Order, User
from backend.schemas import LoginIn, ProfileIn, RegisterIn, UserOut
from backend.services.audit import write_audit

router = APIRouter()
MAX_FAILED_LOGINS = 5
LOCK_MINUTES = 15


def login_response(request: Request, response: Response, user: User) -> dict:
    token = create_access_token(user)
    response.set_cookie(COOKIE_NAME, token, max_age=JWT_EXPIRE_MINUTES * 60, httponly=True, samesite="lax",
                        secure=request.url.scheme == "https")
    return {"access_token": token, "user": UserOut.model_validate(user), "role": user.role}


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email đã được đăng ký")
    user = User(email=email, password_hash=hash_password(body.password), full_name=body.full_name, phone=body.phone,
                address=body.address, segment=body.segment, privacy_consent_at=datetime.now(),
                **body.model_dump(include=set(ProfileIn.model_fields)))
    db.add(user)
    db.commit()
    return login_response(request, response, user)


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    now = datetime.now()
    if user and user.locked_until and user.locked_until > now:
        raise HTTPException(429, f"Tài khoản tạm khóa {LOCK_MINUTES} phút do đăng nhập sai nhiều lần")
    if user is None or not verify_password(body.password, user.password_hash):
        if user:
            user.failed_login_count += 1
            if user.failed_login_count >= MAX_FAILED_LOGINS:
                user.locked_until = now + timedelta(minutes=LOCK_MINUTES)
                user.failed_login_count = 0
        write_audit(db, "login_failed", user.id if user else None)
        db.commit()
        raise HTTPException(401, "Sai email hoặc mật khẩu")
    user.failed_login_count = 0
    user.locked_until = None
    db.commit()
    return login_response(request, response, user)


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.put("/me/profile", response_model=UserOut)
def update_profile(body: ProfileIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Cập nhật thể trạng và dị ứng; nhu cầu dinh dưỡng được tính lại từ các chỉ số này."""
    for field, value in body.model_dump().items():
        setattr(user, field, value)
    db.commit()
    return user


@router.delete("/me")
def delete_me(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Ẩn danh hóa thay vì xóa để giữ số liệu doanh thu (Luật BVDLCN, rủi ro R8)."""
    user.email = f"deleted-{user.id}@fitmeal.invalid"
    user.full_name = "Tài khoản đã xóa"
    user.phone = user.address = None
    user.password_hash = hash_password(secrets.token_urlsafe(32))
    db.execute(update(Order).where(Order.user_id == user.id).values(delivery_address=None))
    db.commit()
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}
