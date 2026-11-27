#!/usr/bin/env python3
"""Giả lập cổng thanh toán FITMEAL (Issue #26).

Ký HMAC-SHA256 trên raw body rồi gọi POST /api/payments/webhook để chuyển
đơn sang `paid`, dùng cho buổi demo thay cho MoMo/VNPay thật.

Chỉ dùng thư viện chuẩn của Python, không cần cài thêm gì.

Cách dùng (backend đang chạy ở cổng 8000, .env có PAYMENT_WEBHOOK_SECRET):

    python scripts/simulate_payment.py --order-id 15 --amount 65000
    python scripts/simulate_payment.py --order-id 15 --amount 65000 --replay
    python scripts/simulate_payment.py --order-id 15 --amount 65000 --bad-signature
    python scripts/simulate_payment.py --order-id 15 --amount 65000 --cookie "<tên>=<JWT>"

--amount phải bằng total_price của đơn (xem ở trang giỏ hàng hoặc kết quả đặt hàng).
Token đăng nhập nằm trong cookie HttpOnly, nên để đọc lại trạng thái đơn hãy
lấy cookie từ DevTools (Application -> Cookies) và truyền qua --cookie;
--token dùng cho trường hợp server nhận header Authorization: Bearer.

Kết quả mong đợi:
    - chữ ký đúng          -> 2xx, đơn chuyển sang paid
    - --replay             -> lần 2 trả 2xx hoặc 409 nhưng KHÔNG xử lý lại
    - --bad-signature      -> 401, đơn không đổi trạng thái

Bí mật: secret chỉ đọc từ biến môi trường hoặc file .env, không nhận qua
tham số dòng lệnh và không bao giờ được in ra.
"""
import argparse
import hashlib
import hmac
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

# --- Theo docs/api_contract.md: payload {order_id, payment_ref, amount, status},
# --- header X-Signature = HMAC-SHA256 (hex) của nguyên body.
WEBHOOK_PATH = "/api/payments/webhook"
SIGNATURE_HEADER = "X-Signature"
SECRET_ENV = "PAYMENT_WEBHOOK_SECRET"
# ------------------------------------------------------------------


def load_dotenv_if_needed() -> None:
    """Nếu biến môi trường chưa có, đọc thêm từ .env (không ghi đè biến sẵn có)."""
    if os.environ.get(SECRET_ENV):
        return
    candidates = [Path.cwd() / ".env", Path(__file__).resolve().parent.parent / ".env"]
    for env_file in candidates:
        if not env_file.is_file():
            continue
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        return


def sign(secret: str, raw_body: bytes) -> str:
    """Cùng công thức với verify_signature() ở phía server."""
    return hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()


def build_body(order_id: int, payment_ref: str, amount: int) -> bytes:
    payload = {
        "order_id": order_id,
        "payment_ref": payment_ref,
        "amount": amount,
        "status": "paid",
    }
    # Gửi đúng các byte đã ký: không để thư viện nào tự serialize lại.
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def http(method: str, url: str, body: bytes | None, headers: dict) -> tuple[int, str]:
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8", "replace")
    except urllib.error.URLError as err:
        sys.exit(f"Không kết nối được tới {url}: {err.reason}. Backend đã chạy chưa?")


def send_webhook(base_url: str, raw_body: bytes, signature: str) -> tuple[int, str]:
    headers = {"Content-Type": "application/json", SIGNATURE_HEADER: signature}
    return http("POST", base_url.rstrip("/") + WEBHOOK_PATH, raw_body, headers)


def show(label: str, status: int, text: str) -> None:
    print(f"[{label}] HTTP {status}: {text.strip()[:300]}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Giả lập webhook thanh toán FITMEAL (ký HMAC-SHA256).")
    parser.add_argument("--order-id", type=int, required=True)
    parser.add_argument("--amount", type=int, required=True, help="Số tiền (VND) của đơn")
    parser.add_argument("--base-url", default=os.environ.get("API_BASE_URL", "http://localhost:8000"))
    parser.add_argument("--payment-ref", help="Mã giao dịch; mặc định SIM-<order_id> để gửi lại là trùng mã")
    parser.add_argument("--replay", action="store_true", help="Gửi lại cùng webhook lần 2 để kiểm tra idempotent")
    parser.add_argument("--bad-signature", action="store_true", help="Cố ý ký sai, mong đợi bị từ chối 401")
    parser.add_argument("--token", default=os.environ.get("FITMEAL_TOKEN"),
                        help="JWT gửi qua header Authorization: Bearer (hoặc biến FITMEAL_TOKEN) để đọc lại đơn")
    parser.add_argument("--cookie", default=os.environ.get("FITMEAL_COOKIE"),
                        help='Cookie đăng nhập dạng "tên=giá_trị" (hoặc biến FITMEAL_COOKIE) để đọc lại đơn')
    args = parser.parse_args()

    load_dotenv_if_needed()
    secret = os.environ.get(SECRET_ENV, "")
    if not secret:
        sys.exit(f"Thiếu {SECRET_ENV}: đặt trong .env hoặc biến môi trường (không truyền qua dòng lệnh).")

    payment_ref = args.payment_ref or f"SIM-{args.order_id}"
    raw_body = build_body(args.order_id, payment_ref, args.amount)
    exit_code = 0

    if args.bad_signature:
        status, text = send_webhook(args.base_url, raw_body, sign(secret + "-sai", raw_body))
        show("chữ ký sai", status, text)
        if status != 401:
            print("!! Server KHÔNG từ chối chữ ký sai (mong đợi 401).")
            exit_code = 1
    else:
        status, text = send_webhook(args.base_url, raw_body, sign(secret, raw_body))
        show("lần 1", status, text)
        if not 200 <= status < 300:
            exit_code = 1
        elif args.replay:
            status2, text2 = send_webhook(args.base_url, raw_body, sign(secret, raw_body))
            show("lần 2 (gửi lại)", status2, text2)
            print("Kiểm tra: lần 2 không được xử lý lại (đơn chỉ chuyển paid 1 lần, payment_ref không trùng trong DB).")
            if not (200 <= status2 < 300 or status2 == 409):
                print("!! Lần 2 phải trả 2xx hoặc 409 (cùng chữ ký hợp lệ, chỉ không được xử lý lại).")
                exit_code = 1

    if args.token or args.cookie:
        headers = {}
        if args.token:
            headers["Authorization"] = f"Bearer {args.token}"
        if args.cookie:
            headers["Cookie"] = args.cookie
        status, text = http("GET", f"{args.base_url.rstrip('/')}/api/orders/{args.order_id}", None, headers)
        show("trạng thái đơn", status, text)

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
