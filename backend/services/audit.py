from sqlalchemy.orm import Session

from backend.models import AuditLog


def write_audit(db: Session, action: str, user_id: int | None = None, detail: dict | None = None) -> None:
    """Thêm một dòng audit vào transaction hiện tại; người gọi tự commit."""
    db.add(AuditLog(user_id=user_id, action=action, detail=detail))
