# Rà soát bảo mật theo RISK_AND_SECURITY (Issue #29)

Ngày rà: 2026-11-11, trên nhánh tích hợp giao diện mới. Mỗi dòng ghi biện pháp đã có, test chứng minh, và phần còn thiếu.
✅ đã xử lý và có test, 🟡 xử lý một phần, ⬜ chưa xử lý.

| Rủi ro | Trạng thái | Đã có | Còn thiếu |
|---|---|---|---|
| R1 Lộ dữ liệu khách | ✅ | Che SĐT `098****123` ở danh sách khách, feedback, truy xuất lô; đánh giá chỉ hiện tên gọi; email xác nhận có dòng chống lừa đảo shipper (`test_order_extras.py`) | |
| R2 Phân quyền, IDOR | ✅ | Router admin chặn ở cấp router; đơn, QR, gói, đổi món của người khác trả 404; `/admin` chặn ở server (`test_security.py`, `test_menu_change.py`) | |
| R3 Lộ secret | ✅ | `.env` trong `.gitignore`, `.env.example` chỉ giá trị giả, CI không cần secret | Mật khẩu tài khoản demo công khai trong README: chỉ dùng cho dữ liệu mô phỏng, không đưa link Render ra ngoài lớp |
| R4 AI/MCP rò rỉ | 🟡 | AI chỉ đọc file `fct_*`, `read_only`, chặn đọc file ngoài, `run_sql` chỉ một câu SELECT, email chỉ tới allowlist (`test_mcp.py`) | Ghi audit từng câu SQL; chế độ `AI_MODE=claude` chưa làm (Data 2, Issue #35) |
| R5 Ngộ độc thực phẩm | ✅ | Mỗi dòng đơn có `batch_code`; admin tra khách cùng lô ở tab Truy xuất lô (`test_order_extras.py`) | |
| R6 Gian lận thanh toán | ✅ | Giá tính ở server; webhook HMAC + `compare_digest` + `payment_ref` duy nhất; khớp số tiền; coupon có hạn, lượt, đơn đầu (`test_security.py`, `test_cancel_order.py`) | |
| R7 XSS, SQL injection | ✅ | Pydantic giới hạn độ dài (kể cả tuỳ chọn món 200 ký tự); SQLAlchemy tham số hóa; giao diện mới không còn `innerHTML` (đã grep); bình luận chứa thẻ HTML hiển thị nguyên văn | |
| R8 Luật BVDLCN | ✅ | Ô đồng ý chính sách khi đăng ký, trang Quyền riêng tư, tự xóa tài khoản (ẩn danh hóa) | |
| R9 Mất dữ liệu | 🟡 | Hướng dẫn `pg_dump` trong README, mock data tạo lại được | Chưa có sao lưu tự động |
| R10 Dò mật khẩu | ✅ | bcrypt, JWT hết hạn, khóa 15 phút sau 5 lần sai, ghi audit | Khóa theo tài khoản nên người khác có thể cố tình khóa tài khoản của bạn; chưa giới hạn theo IP |
| R11 Bom hàng COD | ✅ | COD chỉ cho đơn ≤ 200.000đ hoặc khách đã có đơn paid | |
| R12 Hạ tầng miễn phí | 🟡 | `/health`, `pool_pre_ping`, hướng dẫn mở link trước giờ demo | Render Free vẫn ngủ sau 15 phút |

## Điểm cần nhóm biết thêm
- Chống CSRF dựa vào cookie `SameSite=Lax` và API chỉ nhận JSON. Chưa có CSRF token riêng; đủ cho bài tập, ghi rõ khi thuyết trình.
- Chưa giới hạn tần suất cho đăng ký và form liên hệ: có thể bị spam nếu link bị lộ.
- Security headers: `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy` có trên mọi trang (`test_security.py`).
