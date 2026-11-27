"""Email xác nhận đơn hàng qua Gmail SMTP. Thiếu cấu hình SMTP (ví dụ trên Render Free) thì bỏ qua, không báo lỗi."""
import logging
import os
import smtplib
from email.message import EmailMessage

from backend.services.pricing import format_vnd

log = logging.getLogger("uvicorn.error")
ANTI_SCAM = "FITMEAL không bao giờ yêu cầu chuyển khoản qua shipper."


def smtp_configured() -> bool:
    return bool(os.getenv("SMTP_USER") and os.getenv("SMTP_APP_PASSWORD"))


def order_confirmation(to_email: str, order_id: int, total_price: int, lines: list[str]) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = f"[FITMEAL] Xác nhận đơn #{order_id}"
    message["From"] = os.getenv("SMTP_USER", "")
    message["To"] = to_email
    body = "\n".join([
        f"Cảm ơn bạn đã đặt hàng tại FITMEAL. Đơn #{order_id} đang chờ thanh toán.", "",
        *[f"- {line}" for line in lines], "",
        f"Tổng thanh toán: {format_vnd(total_price)}", "",
        ANTI_SCAM,
        "Đây là dự án học tập, thanh toán là mô phỏng.",
    ])
    message.set_content(body)
    return message


def send_order_confirmation(to_email: str, order_id: int, total_price: int, lines: list[str]) -> bool:
    """Chạy nền sau khi trả kết quả đặt hàng; lỗi gửi mail chỉ ghi log, không làm hỏng đơn."""
    if not smtp_configured():
        return False
    try:
        with smtplib.SMTP(os.getenv("SMTP_HOST", "smtp.gmail.com"), int(os.getenv("SMTP_PORT", "587")), timeout=15) as server:
            server.starttls()
            server.login(os.environ["SMTP_USER"], os.environ["SMTP_APP_PASSWORD"])
            server.send_message(order_confirmation(to_email, order_id, total_price, lines))
        return True
    except (smtplib.SMTPException, OSError) as error:
        log.warning("Không gửi được email xác nhận đơn #%s: %s", order_id, error)
        return False
