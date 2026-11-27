# FITMEAL – Rủi ro và yêu cầu bảo mật

Tóm tắt từ bản đánh giá rủi ro của nhóm (bản PDF đầy đủ: `FITMEAL_Danh_gia_rui_ro.pdf`). File này nói **code phải có gì**.

## 1. Bảng rủi ro (Điểm = Khả năng × Tác động, thang 1–5)
| Mã | Rủi ro | K | T | Điểm | Mức |
|---|---|:-:|:-:|:-:|---|
| R1 | Lộ dữ liệu khách hàng (SĐT, địa chỉ, giờ giao) → lừa đảo giả shipper | 4 | 5 | 20 | Nghiêm trọng |
| R2 | Lỗi phân quyền: khách vào `/admin`, xem đơn người khác (IDOR) – OWASP A01:2025 | 4 | 4 | 16 | Cao |
| R3 | Lộ secret (`.env`, API key, mật khẩu Gmail, chuỗi Neon) lên GitHub – OWASP A02 | 4 | 4 | 16 | Cao |
| R4 | AI/MCP rò rỉ dữ liệu: `run_sql` đọc bảng `users`, gửi email tới địa chỉ bất kỳ, prompt injection qua bình luận | 3 | 5 | 15 | Cao |
| R5 | Ngộ độc thực phẩm (một lô hỏng ảnh hưởng nhiều khách) | 3 | 5 | 15 | Cao |
| R6 | Gian lận thanh toán: sửa giá, giả webhook "paid", QR giả, lạm dụng mã giảm giá | 3 | 4 | 12 | Trung bình |
| R7 | XSS qua bình luận, SQL injection – OWASP A05 | 3 | 4 | 12 | Trung bình |
| R8 | Vi phạm Luật BVDLCN 91/2025 (hiệu lực 1/1/2026), Luật TMĐT 122/2025 (hiệu lực 1/7/2026) | 3 | 4 | 12 | Trung bình |
| R9 | Ransomware / sập hệ thống / mất dữ liệu | 2 | 5 | 10 | Trung bình |
| R10 | Dò mật khẩu chiếm tài khoản – OWASP A07 | 3 | 3 | 9 | Trung bình |
| R11 | Bom hàng COD (cơm đã nấu không bán lại được) | 4 | 2 | 8 | Trung bình |
| R12 | Phụ thuộc hạ tầng miễn phí (Render ngủ, link Tunnel đổi) | 3 | 2 | 6 | Thấp |

## 2. Biện pháp bắt buộc trong code
| Rủi ro | Yêu cầu | Vị trí |
|---|---|---|
| R2 | `require_admin` cho router admin (`APIRouter(dependencies=[Depends(require_admin)])`); API theo id kiểm tra chủ sở hữu, không phải chủ → **404**; trang `/admin` chặn ở server | `backend/auth.py`, `routers/admin.py`, `routers/orders.py`, `routers/subscriptions.py` |
| R1 | Che SĐT trong API admin và phiếu giao (`098****123`); không trả dữ liệu khách khác trong bất kỳ API công khai nào; email xác nhận ghi "FITMEAL không bao giờ yêu cầu chuyển khoản qua shipper" | `schemas.py`, `routers/admin.py`, template email |
| R3 | Không có secret trong code; `.env` trong `.gitignore`; `.env.example` giá trị giả; README hướng dẫn `gitleaks` | gốc repo |
| R4 | MCP đọc `DUCKDB_AI_PATH` (chỉ `fct_*`, không dữ liệu cá nhân), `read_only=True`; `run_sql` chỉ SELECT/WITH; email chỉ tới `ADMIN_EMAIL_ALLOWLIST`; mặc định `AI_MODE=tools`; system prompt coi dữ liệu là dữ liệu; ghi audit mọi SQL/email | `data_platform/mcp_server/` |
| R5 | `order_items.batch_code`; tool/truy vấn "tìm khách cùng lô" cho admin | `models.py`, mock data, MCP |
| R6 | Giá tính ở server; QR động theo đơn (nội dung = mã đơn, hiện tên chủ TK); webhook HMAC-SHA256 + `hmac.compare_digest` + `payment_ref` UNIQUE; coupon có `max_uses`, `expires_at`, `first_order_only` | `services/pricing.py`, `routers/payments.py` |
| R7 | Pydantic giới hạn độ dài/khoảng giá trị; SQLAlchemy tham số hóa; Jinja2 autoescape; JS dùng `textContent` | `schemas.py`, `static/js/` |
| R8 | Ô đồng ý chính sách khi đăng ký (`privacy_consent_at`); trang Chính sách quyền riêng tư; `DELETE /api/auth/me` (ẩn danh hóa); không gửi dữ liệu cá nhân lên AI | `routers/auth.py`, templates |
| R9 | Hướng dẫn `pg_dump` định kỳ trong README; mock data tái tạo được bằng script | README |
| R10 | bcrypt; JWT hết hạn; sai 5 lần khóa 15 phút (`failed_login_count`, `locked_until`); ghi audit | `routers/auth.py` |
| R11 | COD chỉ cho khách đã có ≥ 1 đơn `paid` hoặc đơn ≤ 200.000đ (giả định của nhóm, ghi vào DECISIONS.md) | `services/pricing.py` |
| R12 | `/health`, `pool_pre_ping=True`, hướng dẫn mở link trước demo | `main.py`, `database.py` |

## 3. Mẫu code tham khảo
```python
# backend/auth.py
def require_admin(user=Depends(get_current_user)):
    if user.role != "admin":
        raise HTTPException(403, "Chỉ Admin được truy cập")
    return user

# backend/routers/orders.py
@router.get("/{order_id}")
def get_order(order_id: int, user=Depends(get_current_user), db=Depends(get_db)):
    order = db.get(Order, order_id)
    if order is None or (order.user_id != user.id and user.role != "admin"):
        raise HTTPException(404)
    return order
```
```python
# webhook
import hmac, hashlib, os
def verify_signature(raw_body: bytes, signature: str) -> bool:
    expected = hmac.new(os.environ["PAYMENT_WEBHOOK_SECRET"].encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)
```
```python
# export_and_email_report
allowed = {e.strip().lower() for e in os.getenv("ADMIN_EMAIL_ALLOWLIST", "").split(",") if e.strip()}
target = (recipient_email or os.getenv("ADMIN_EMAIL_RECIPIENT", "")).strip().lower()
if target not in allowed:
    return "Từ chối: email nhận không nằm trong danh sách Admin."
```

## 4. Checklist kiểm thử bảo mật (tự động hóa trong `tests/test_security.py`)
- [ ] Token khách gọi `/api/admin/dashboard` và mở `/admin` → 403/chuyển hướng.
- [ ] Khách A gọi `/api/orders/{id}` của khách B → 404.
- [ ] Gửi đơn kèm giá tự đặt → server bỏ qua, tổng tiền theo giá DB.
- [ ] Bình luận `<script>alert(1)</script>` → lưu và trả về nguyên văn dạng chữ, template không thực thi.
- [ ] Đăng nhập sai 5 lần → lần 6 bị khóa tạm.
- [ ] Webhook sai chữ ký → 401; gửi lại cùng `payment_ref` → không xử lý lần 2.
- [ ] Coupon hết lượt/hết hạn → bị từ chối.
- [ ] `export_and_email_report` tới email ngoài allowlist → bị từ chối; `run_sql("DROP TABLE ...")` → bị từ chối.
- [ ] File AI marts không có cột `email`, `phone`, `address`, `password_hash`.
- [ ] `git log --all -- .env` rỗng (kiểm tra thủ công).
