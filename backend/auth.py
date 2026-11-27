"""Đăng nhập JWT và phân quyền. Token nằm trong cookie HttpOnly để JS không đọc được và trang /admin chặn được ở server;
Swagger và script vẫn dùng header Authorization: Bearer."""
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import User
from backend.services.audit import write_audit

ALGORITHM = "HS256"
COOKIE_NAME = "access_token"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
SECRET_KEY = os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(32)
if not os.getenv("JWT_SECRET_KEY"):
    logging.getLogger("uvicorn.error").warning("Chưa đặt JWT_SECRET_KEY: dùng khóa tạm, khởi động lại sẽ mất phiên đăng nhập")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


def create_access_token(user: User) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(user.id), "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)


def user_from_request(request: Request, db: Session) -> User | None:
    header = request.headers.get("authorization", "")
    token = header[7:] if header.lower().startswith("bearer ") else request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    try:
        return db.get(User, int(jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])["sub"]))
    except (JWTError, KeyError, ValueError):
        return None


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = user_from_request(request, db)
    if user is None:
        raise HTTPException(401, "Chưa đăng nhập")
    return user


def require_admin(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    if user.role != "admin":
        write_audit(db, "admin_access_denied", user.id, {"path": request.url.path})
        db.commit()
        raise HTTPException(403, "Chỉ Admin được truy cập")
    return user
