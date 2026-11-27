"""Thanh toán MÔ PHỎNG: QR chỉ chứa nội dung chuyển khoản theo đơn, không thu tiền thật."""
import io

import qrcode

ACCOUNT = {"bank": "Ngân hàng mô phỏng", "account_no": "0000 1234 5678", "account_name": "CONG TY FITMEAL (MO PHONG)"}


def transfer_info(order_id: int, amount: int) -> dict:
    return {**ACCOUNT, "amount": amount, "content": f"FITMEAL{order_id}"}


def qr_png(order_id: int, amount: int, method: str) -> bytes:
    info = transfer_info(order_id, amount)
    image = qrcode.make(f"{method.upper()}|{info['account_name']}|{amount}|{info['content']}")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
