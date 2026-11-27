# Test cases

Ba lớp kiểm thử, chạy theo thứ tự:

1. **Unit/API** (`pytest -q`, 189 test): logic tiền, bảo mật, phân quyền, webhook, gói định kỳ, dinh dưỡng, dashboard, email báo cáo. Chạy trên CI mỗi PR.
2. **Đầu-cuối** (`python scripts/e2e_smoke.py`): gọi web đang chạy như một khách thật và một Admin thật, in bảng ĐẠT/LỖI theo mã test case bên dưới. Trên web thật chỉ chạy `--base <url> --public-only` (không tạo tài khoản, không đặt đơn).
3. **Giao diện** (người thử bằng trình duyệt): bố cục, chữ, màu, điện thoại.

Mỗi lỗi tìm thấy ghi vào Issues với nhãn `bug`.

## Lần chạy gần nhất: 19/11/2026 (bản v1.1)

| Lớp | Môi trường | Kết quả |
|---|---|---|
| pytest | máy dev + CI | 189/189 đạt |
| e2e_smoke.py (đầy đủ) | localhost | 73/73 đạt |
| e2e_smoke.py `--public-only` | Render (sau deploy) | 20/20 đạt |
| Mở trang thủ công | GitHub Pages | Trang chủ, gói, giỏ, liên hệ, chính sách, chi tiết món đều mở được |
| Giao diện | Chrome, 375 / 1024 / 1440 px (theme khay inox, chỉ có nền sáng) | đạt, ghi chú bên dưới |
| Dashboard `/admin` | localhost | 8 thẻ KPI và 7 biểu đồ hiện đủ, số khớp kho dữ liệu |
| Email báo cáo insight | máy dev, Gmail thật | gửi tới email Admin trong allowlist, có 4 biểu đồ và file CSV |

## Luồng chính

| Mã | Chức năng | Bước kiểm tra | Mong muốn | Cách kiểm | Kết quả |
|---|---|---|---|---|---|
| TC-01 | Các trang mở được | Mở `/`, `/subscription`, `/cart`, `/contact`, `/policy`, `/login`, `/meals/1`, `/health` | Mã 200, `/health` trả `ok: true` | e2e | Đạt |
| TC-02 | Lọc, tìm kiếm | Chọn Gym, loại Cá; gõ "măng tây" | Chỉ món Gym loại Cá; tìm theo nguyên liệu ra Cơm cá hồi | e2e + trình duyệt | Đạt |
| TC-03 | Sắp xếp | Chọn "Giá thấp đến cao" | Giá tăng dần | e2e | Đạt |
| TC-04 | Đăng ký, đăng nhập, đăng xuất | Tạo tài khoản mới, đăng nhập, xem Tài khoản, đăng xuất | Menu đổi trạng thái; sau đăng xuất `/api/auth/me` trả 401 | e2e + trình duyệt | Đạt |
| TC-05 | Ảnh, dinh dưỡng | Mở trang chủ | Mọi món có ảnh, calo; ảnh món lẻ và gói cùng khung 4:3 | e2e + trình duyệt | Đạt |
| TC-06 | Giỏ hàng, thanh toán QR | Chọn "Sốt riêng, Cay vừa", 2 phần; mã `FITMEAL10`; QR MoMo | Tổng = tiền hàng − 10% + 15.000 ₫; có ảnh QR; tùy chọn hiện trong chi tiết đơn | e2e | Đạt |
| TC-07 | Hủy đơn | Hủy đơn đang chờ thanh toán | Đơn thành Đã hủy, tồn kho được hoàn | e2e | Đạt |
| TC-08 | Khuyến mại | Xem thẻ món | Giá cũ gạch ngang, giá mới "65.000 ₫" | e2e + trình duyệt | Đạt |
| TC-09 | COD | Đặt COD nhỏ; Admin chuyển đủ 6 bước | Giao xong đơn thành Đã thanh toán (tính doanh thu) | e2e | Đạt |
| TC-10 | Liên hệ | Gửi form Liên hệ | Admin thấy ở đầu tab Phản hồi | e2e | Đạt |
| TC-11 | Đánh giá | Khách đã mua gửi 4 sao + nhận xét | Hiện ở đầu danh sách đánh giá | e2e | Đạt |
| TC-12 | Trang quản trị | Admin: xem biểu đồ, tìm đơn theo mã, chuyển bước, thêm/sửa/xóa món, tra mã lô | Số liệu và trạng thái đổi đúng | e2e + trình duyệt | Đạt |
| TC-13 | Đổi món gói | Đổi bữa tối sang món cùng chế độ | Được ghi nhận | e2e | Đạt |
| TC-14 | Gói định kỳ | Đăng ký gói Gym 7 ngày | Giá 1.365.000 ₫ do server tính; có đủ 9 gói | e2e | Đạt |
| TC-15 | Phân trang Admin | Mở trang 2 của Gói, Khách hàng, Phản hồi | 20 dòng/trang, có thanh chuyển trang | e2e + trình duyệt | Đạt |
| TC-16 | Gói hết hạn | Mở tab Gói sau ngày kết thúc | Gói tự chuyển "Đã kết thúc" | e2e + pytest | Đạt |
| TC-17 | Trợ lý AI | Bấm một câu hỏi có sẵn | Bảng kết quả nhãn tiếng Việt; bản Render báo đang tắt | e2e + trình duyệt | Đạt |
| TC-18 | Responsive | Mở trên 375 px | Không kéo ngang, có nút menu ☰, biểu đồ không đè chữ | trình duyệt | Đạt (cần thử thêm trên điện thoại thật, issue #17) |
| TC-19 | Chính sách | Mở `/policy` | Đủ 6 mục theo bản 19/11/2026 của nhóm (đổi trả, chất lượng và ATTP, vận chuyển, thanh toán và hủy đơn, quyền riêng tư, liên hệ); link `/policy#privacy` trỏ đúng mục 5 | trình duyệt + đối chiếu từng dòng | Đạt |
| TC-20 | Google Maps, liên hệ | Mở `/contact` | Bản đồ hiện; email, số điện thoại, Facebook, TikTok là thông tin thật | trình duyệt + e2e | Đạt; địa chỉ bếp giữ bản tạm theo quyết định của nhóm (issue #15 đã đóng) |
| TC-21 | Dashboard theo dõi | Admin mở tab Tổng quan | 8 thẻ KPI, 7 biểu đồ; biểu đồ xu hướng chỉ lấy tháng đã kết thúc; kế hoạch Bảng 7.3 | pytest + trình duyệt | Đạt |
| TC-22 | Email báo cáo insight | Admin bật gửi email ở Trợ lý hoặc Streamlit | Thư có tóm tắt, điểm chính, 4 biểu đồ, đề xuất, CSV; email ngoài allowlist bị từ chối | pytest + gửi thật | Đạt |

## Luồng lỗi

| Mã | Tình huống | Mong muốn | Cách kiểm | Kết quả |
|---|---|---|---|---|
| TC-E01 | Đặt hàng khi giỏ rỗng | Báo lỗi, không tạo đơn | e2e | Đạt |
| TC-E02 | Đặt vượt tồn kho | Báo không đủ hàng (409), không tạo đơn | e2e | Đạt |
| TC-E03 | Mã `HETHAN`, `HETLUOT` | Bị từ chối | e2e | Đạt |
| TC-E04 | COD đơn trên 200.000 ₫ với khách mới | Bị từ chối | e2e | Đạt |
| TC-E05 | Khách thường mở `/admin` hoặc gọi API admin | Bị chuyển đi / 403 | e2e | Đạt |
| TC-E06 | Sai mật khẩu 5 lần | Khóa 15 phút (429) | e2e | Đạt |
| TC-E07 | Hủy đơn lần hai / đơn đã thanh toán | Bị từ chối (409) | e2e + pytest | Đạt |
| TC-E08 | Đổi món sang chế độ khác hoặc ngày ngoài gói | Bị từ chối | e2e | Đạt |
| TC-E09 | Đánh giá món chưa mua | Bị từ chối (403) | e2e | Đạt |
| TC-E10 | Gia hạn gói chưa thanh toán | Bị từ chối (409) | e2e | Đạt |
| TC-E11 | Admin chuyển bước đơn online chưa trả / đơn đã hủy | Bị từ chối (409) | pytest | Đạt |
| TC-32 | Tính nhu cầu dinh dưỡng từ chỉ số cơ thể; đăng ký thiếu chỉ số; cập nhật hồ sơ | Nam 70 kg, 175 cm, 25 tuổi, vừa, giữ dáng = 2.590 kcal; thiếu chỉ số hoặc ngoài khoảng bị 400 | e2e + pytest | Đạt |
| TC-33 | Tinh chỉnh khẩu phần món lẻ và đặt hàng | Server trả giá, bảng nguyên liệu, cảnh báo; giá client gửi bị bỏ qua; món dị ứng bị 400 | e2e + pytest | Đạt |
| TC-34 | Xem trước, đặt gói và đổi món theo thể trạng | 7 ngày x 3 bữa, loại món dị ứng, lưu 21 bữa kèm khẩu phần; thiếu hồ sơ 409; đổi sang món dị ứng 400 | e2e + pytest | Đạt |
| TC-30 | Gọi API admin khi chưa đăng nhập | 401 | e2e | Đạt |
| TC-31 | Nhập sai định dạng (email, mật khẩu ngắn) | Báo lỗi tiếng Việt theo tên ô | e2e + pytest | Đạt |

## Ghi chú giao diện

- Console có lỗi 401 của `/api/auth/me` khi khách chưa đăng nhập: đây là cách web hỏi "đã đăng nhập chưa", không phải lỗi.
- Gửi email báo cáo thật: đã gửi được từ máy dev (issue #36 đã đóng). Bản Render không gửi email vì tắt Trợ lý (`AI_MODE=off`).
- Chưa kiểm: thanh toán qua cổng thật (nhóm quyết định giữ thanh toán mô phỏng), điện thoại thật (issue #17), dashboard `/admin` khi đăng nhập trên Render (đã kiểm trên máy).
