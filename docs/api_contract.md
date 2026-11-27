# API Contract

BA/QA giữ file này. Bảng gốc: `IMPLEMENTATION_PLAN.md` mục 6. Chi tiết dữ liệu vào/ra: mở Swagger tại `/docs` khi chạy backend.

Quy ước lỗi: 400 dữ liệu sai, 401 chưa đăng nhập, 403 không đủ quyền, 404 không thấy, 409 hết hàng/xung đột, 429 tài khoản tạm khóa, 501 chưa làm.

Khác với bảng gốc, đã chốt khi dựng bản nền:

| API | Thay đổi | Lý do |
|---|---|---|
| `POST /api/auth/logout` | Thêm mới | Token nằm trong cookie HttpOnly nên JS không tự xóa được |
| `POST /api/subscriptions` | Thêm `delivery_address` vào dữ liệu gửi lên; trả thêm `order_id` | Cần địa chỉ giao và mã đơn để thanh toán |
| `GET /api/meals` | Thêm `size` (mặc định 12, tối đa 60) | Phân trang |
| `GET /api/payments/{order_id}/qr.png` | Thêm mới, chỉ chủ đơn hoặc admin | `qr_url` trong kết quả đặt hàng trỏ tới đây |
| `POST /api/payments/webhook` | Payload `{order_id, payment_ref, amount, status}`, header `X-Signature` = HMAC-SHA256 của nguyên body | Chống giả webhook |
| `POST /api/orders` | Khách thường luôn bị coi là `sales_channel=website`; mỗi món có thêm `options` (≤200 ký tự: sốt, độ cay, ghi chú) | Chống tự khai GrabFood để né phí ship; giao diện mới cho chọn tuỳ chọn từng món |
| `GET /api/meals` | Thêm `category` (Gà, Bò, Cá, Heo, Chay, Salad, Món kèm, Gói); trả thêm `category`, `ingredients` `[[tên, gam, kcal]]`; `q` tìm cả trong nguyên liệu | Thiết kế mới của team Frontend |
| `GET /api/orders`, `/api/orders/{id}` | Mỗi món trả thêm `name`, `options` | Hiện chi tiết đơn |
| `POST /api/orders/{id}/cancel` | Thêm mới (chủ đơn hoặc admin, chỉ đơn `pending`) | Issue #25 |
| `PATCH /api/subscriptions/{id}/menu`, `GET /api/subscriptions/{id}/menu` | Đổi món một bữa, lưu vào bảng `subscription_menu_changes` (một dòng mỗi gói/ngày/bữa) | Issue #22 |
| `GET /api/admin/dashboard` | Thêm `revenue_today`, `revenue_month`, `orders_today`, `open_orders`, `monthly_revenue`, `revenue_by_channel`, `top_meals` | Trang quản trị mới |
| `GET /api/admin/orders` | Trả `{items, total, page, page_size}`, lọc `q` (mã đơn hoặc tên khách), `status`, `fulfillment_status`, 10 đơn/trang | Tìm kiếm và phân trang |
| `GET /api/admin/batches/{batch_code}` | Thêm mới: khách cùng lô chế biến, SĐT đã che | Issue #28, rủi ro R5 |

TODO(ba-qa): ghi ví dụ request/response cho từng API.
