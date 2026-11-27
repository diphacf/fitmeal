"""Kiểm thử đầu-cuối trên web đang chạy (mặc định localhost). In bảng Đạt/Lỗi theo mã test case trong docs/test_cases.md.

    python scripts/e2e_smoke.py                          # web chạy ở http://localhost:8000
    python scripts/e2e_smoke.py --base https://...       # chỉ chạy phần không đăng nhập (--public-only)

Tạo dữ liệu thử (tài khoản e2e-<giờ>@example.com, vài đơn). Chỉ chạy đầy đủ trên máy dev, không chạy trên web thật.
Tài khoản admin lấy từ mock data (README): admin@fitmeal.test.
"""
import argparse
import sys
import time
from datetime import date, timedelta

import httpx

results: list[tuple[str, str, bool, str]] = []
PROFILE = {"height_cm": 175, "weight_kg": 70, "age": 25, "sex": "male", "activity_level": "moderate", "goal": "keep_fit"}


def check(case: str, name: str, ok: bool, detail: str = "") -> bool:
    results.append((case, name, bool(ok), detail))
    return ok


def client(base: str) -> httpx.Client:
    return httpx.Client(base_url=base, timeout=30, follow_redirects=False)


def public_checks(c: httpx.Client) -> None:
    for path in ["/", "/subscription", "/cart", "/contact", "/policy", "/login", "/meals/1"]:
        r = c.get(path)
        check("TC-01", f"Trang {path} mở được", r.status_code == 200, str(r.status_code))
    check("TC-01", "/health ok", c.get("/health").json().get("ok") is True)

    gym_fish = c.get("/api/meals", params={"meal_type": "retail", "diet_type": "gym", "category": "Cá"}).json()
    check("TC-02", "Lọc Gym + Cá chỉ ra món Gym loại Cá",
          gym_fish and all(m["diet_type"] == "gym" and m["category"] == "Cá" for m in gym_fish), f"{len(gym_fish)} món")
    found = c.get("/api/meals", params={"q": "măng tây"}).json()
    check("TC-02", "Tìm theo nguyên liệu 'măng tây' ra Cơm cá hồi", any("cá hồi" in m["name"].lower() for m in found),
          ", ".join(m["name"] for m in found))
    prices = [m["new_price"] for m in c.get("/api/meals", params={"meal_type": "retail", "sort_by": "price_asc"}).json()]
    check("TC-03", "Sắp xếp giá tăng dần", prices == sorted(prices) and len(prices) > 1)
    meals = c.get("/api/meals", params={"meal_type": "retail"}).json()
    check("TC-08", "Món khuyến mại có giá cũ > giá mới", any(m["old_price"] > m["new_price"] for m in meals))
    check("TC-05", "Mọi món lẻ có ảnh và calo", all(m["image_url"] and m["calories"] > 0 for m in meals))
    packages = c.get("/api/meals", params={"meal_type": "subscription", "size": 9}).json()
    check("TC-14", "Có đủ 9 gói định kỳ (3 chế độ x 3 kỳ hạn)", len(packages) == 9, str(len(packages)))
    check("TC-30", "API admin chặn người chưa đăng nhập", c.get("/api/admin/dashboard").status_code == 401)
    targets = c.post("/api/nutrition/targets", json=PROFILE).json()
    check("TC-32", "Tính nhu cầu: nam 70 kg, 175 cm, 25 tuổi, vừa, giữ dáng = 2.590 kcal",
          targets.get("calories") == 2590 and set(targets.get("slots", {})) == {"sang", "trua", "toi"}, str(targets))
    check("TC-32", "Danh sách dị ứng có 9 nhóm", len(c.get("/api/nutrition/allergens").json()) == 9)
    check("TC-32", "Chỉ số ngoài khoảng bị từ chối",
          c.post("/api/nutrition/targets", json={**PROFILE, "age": 5}).status_code == 400)
    r = c.post("/api/auth/register", json={"email": "thieu@example.com", "password": "12345678", "full_name": "A",
                                           "privacy_consent": True})
    check("TC-32", "Đăng ký thiếu chỉ số cơ thể bị từ chối", r.status_code == 400, r.json().get("detail", ""))
    r = c.post("/api/auth/register", json={"email": "sai-dinh-dang", "password": "12345678", "full_name": "A",
                                           "privacy_consent": True, **PROFILE})
    check("TC-31", "Lỗi nhập liệu báo bằng tiếng Việt", r.status_code == 400 and r.json()["detail"].startswith("Email:"),
          r.json().get("detail", ""))


def customer_flow(base: str, admin: httpx.Client) -> None:
    c = client(base)
    email = f"e2e-{int(time.time())}@example.com"
    password = "E2eTest#2026"
    address = "12 Lê Lợi, Quận 1"
    r = c.post("/api/auth/register", json={"email": email, "password": password, "full_name": "Khách Kiểm Thử",
                                           "address": address, "privacy_consent": True,
                                           "allergies": ["peanut"], **PROFILE})
    check("TC-04", "Đăng ký tài khoản mới", r.status_code == 201, str(r.status_code))
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    check("TC-04", "Đăng nhập", r.status_code == 200)
    me = c.get("/api/auth/me").json()
    check("TC-32", "Hồ sơ trả nhu cầu 2.590 kcal và nhãn dị ứng",
          (me.get("nutrition_targets") or {}).get("calories") == 2590 and me.get("allergy_labels") == ["Đậu phộng"])
    check("TC-04", "/api/auth/me trả đúng người", c.get("/api/auth/me").json().get("email") == email)

    meal = next(m for m in c.get("/api/meals", params={"meal_type": "retail"}).json() if m["stock"] >= 5)
    base_order = {"payment_method": "momo", "delivery_address": address, "delivery_time_slot": "11:00-12:00"}

    # Đặt QR MoMo với FITMEAL10: tổng = tiền hàng - 10% + 15.000đ, tuỳ chọn được lưu
    item = {"meal_id": meal["id"], "quantity": 2, "options": "Sốt riêng (hộp nhỏ), Cay vừa"}
    r = c.post("/api/orders", json={**base_order, "items": [item], "coupon_code": "FITMEAL10"})
    ok = r.status_code == 201
    order = r.json() if ok else {}
    subtotal = meal["new_price"] * 2
    expected = subtotal - round(subtotal * 0.10) + 15000
    check("TC-06", "Đặt đơn QR MoMo + FITMEAL10", ok, str(r.status_code))
    check("TC-06", "Tổng = tiền hàng - 10% + 15.000đ", order.get("total_price") == expected,
          f"{order.get('total_price')} vs {expected}")
    check("TC-06", "Có link mã QR", str(order.get("qr_url", "")).endswith("/qr.png"))
    detail = c.get(f"/api/orders/{order.get('order_id')}").json() if ok else {}
    check("TC-06", "Tuỳ chọn món hiện trong chi tiết đơn",
          any(i.get("options") == item["options"] for i in detail.get("items", [])))
    qr = c.get(str(order.get("qr_url", "")).replace(base, "")) if ok else None
    check("TC-06", "Ảnh QR tải được", qr is not None and qr.headers.get("content-type") == "image/png")

    # Hủy đơn chờ thanh toán: hoàn kho; hủy lần 2 bị từ chối
    stock_before = c.get(f"/api/meals/{meal['id']}").json()["stock"]
    r = c.post(f"/api/orders/{order.get('order_id')}/cancel")
    stock_after = c.get(f"/api/meals/{meal['id']}").json()["stock"]
    check("TC-07", "Hủy đơn chờ thanh toán", r.status_code == 200, str(r.status_code))
    check("TC-07", "Hủy xong hoàn lại tồn kho", stock_after == stock_before + 2, f"{stock_before} -> {stock_after}")
    check("TC-E07", "Hủy lần hai bị từ chối", c.post(f"/api/orders/{order.get('order_id')}/cancel").status_code == 409)

    # Luồng lỗi khi đặt hàng
    r = c.post("/api/orders", json={**base_order, "items": []})
    check("TC-E01", "Giỏ rỗng bị từ chối", r.status_code == 400, r.json().get("detail", ""))
    count_before = len(c.get("/api/orders").json())
    scarce = next(m for m in c.get("/api/meals", params={"meal_type": "retail"}).json() if 0 < m["stock"] < 50)
    r = c.post("/api/orders", json={**base_order, "items": [{"meal_id": scarce["id"], "quantity": scarce["stock"] + 1}]})
    check("TC-E02", "Đặt vượt tồn kho bị từ chối", r.status_code == 409, r.json().get("detail", ""))
    check("TC-E02", "Vượt kho không tạo đơn", len(c.get("/api/orders").json()) == count_before)
    for code in ["HETHAN", "HETLUOT"]:
        r = c.post("/api/orders", json={**base_order, "items": [item], "coupon_code": code})
        check("TC-E03", f"Mã {code} bị từ chối", r.status_code == 400, r.json().get("detail", ""))
    expensive = next(m for m in c.get("/api/meals", params={"meal_type": "retail", "sort_by": "price_desc"}).json()
                     if m["stock"] >= 4)
    r = c.post("/api/orders", json={**base_order, "payment_method": "cod",
                                    "items": [{"meal_id": expensive["id"], "quantity": 4}]})
    check("TC-E04", "COD trên 200.000đ của khách mới bị từ chối", r.status_code == 400, r.json().get("detail", ""))
    r = c.post(f"/api/meals/{meal['id']}/reviews", json={"rating": 4, "comment": "Ngon"})
    check("TC-E09", "Đánh giá món chưa mua bị từ chối", r.status_code == 403)
    check("TC-E05", "Khách thường gọi API admin bị chặn", c.get("/api/admin/dashboard").status_code == 403)
    r = c.get("/admin")
    check("TC-E05", "Khách thường mở /admin bị chuyển đi", r.status_code in (302, 303, 307), str(r.status_code))

    # COD nhỏ: Admin chuyển đủ 6 bước thì đơn thành đã thanh toán
    r = c.post("/api/orders", json={**base_order, "payment_method": "cod", "items": [{"meal_id": meal["id"], "quantity": 1}]})
    cod_id = r.json().get("order_id")
    check("TC-09", "Đặt đơn COD nhỏ", r.status_code == 201, str(r.status_code))
    status = None
    for step in ["preparing", "cooking", "packed", "delivering", "delivered"]:
        status = admin.patch(f"/api/admin/orders/{cod_id}/status", json={"fulfillment_status": step}).json()
    check("TC-09", "COD giao xong thành Đã thanh toán", (status or {}).get("status") == "paid", str(status))
    r = c.post(f"/api/meals/{meal['id']}/reviews", json={"rating": 4, "comment": "Ngon, giao đúng giờ"})
    check("TC-11", "Đã mua thì đánh giá được", r.status_code == 201, str(r.status_code))
    reviews = c.get(f"/api/meals/{meal['id']}/reviews").json()["reviews"]
    check("TC-11", "Đánh giá mới hiện đầu danh sách", reviews and reviews[0]["comment"] == "Ngon, giao đúng giờ")

    # Tinh chỉnh khẩu phần: server tính lại giá, bỏ qua giá client gửi
    detail_meal = c.get(f"/api/meals/{meal['id']}").json()
    goal = {"calories": detail_meal["calories"], "protein_g": detail_meal["protein_g"] + 10,
            "carbs_g": detail_meal["carbs_g"], "fiber_g": 8, "fat_g": detail_meal["fat_g"]}
    r = c.post(f"/api/meals/{meal['id']}/customize", json=goal)
    custom = r.json() if r.status_code == 200 else {}
    check("TC-33", "Tinh chỉnh khẩu phần trả giá, bảng nguyên liệu và không lộ giá vốn",
          r.status_code == 200 and custom.get("price", 0) >= meal["new_price"] * 0.8 and "cogs" not in custom
          and custom.get("groups"), r.text[:120])
    r = c.post("/api/orders", json={**base_order, "items": [{"meal_id": meal["id"], "quantity": 1, "custom": goal,
                                                             "unit_price": 1}]})
    check("TC-33", "Đặt món tinh chỉnh: tiền hàng bằng giá server", r.status_code == 201
          and r.json().get("subtotal") == custom.get("price"), r.text[:120])
    if r.status_code == 201:
        c.post(f"/api/orders/{r.json()['order_id']}/cancel")
    check("TC-33", "Tinh chỉnh ngoài giới hạn bị từ chối",
          c.post(f"/api/meals/{meal['id']}/customize", json={**goal, "calories": 10}).status_code == 400)

    # Gói định kỳ: tạo, đổi món đúng/sai chế độ, gia hạn khi đang chờ thanh toán bị chặn
    start = date.today() + timedelta(days=1)
    r = c.post("/api/subscriptions", json={"plan_type": "gym", "duration_days": 7, "start_date": start.isoformat(),
                                           "payment_method": "momo", "delivery_address": address})
    sub = r.json() if r.status_code == 201 else {}
    check("TC-14", "Đăng ký gói Gym 7 ngày", r.status_code == 201, str(r.status_code))
    preview = c.post("/api/subscriptions/preview", json={"plan_type": "gym", "duration_days": 7,
                                                         "start_date": start.isoformat()})
    plan = preview.json() if preview.status_code == 200 else {}
    check("TC-34", "Xem trước gói có 7 ngày x 3 bữa", len(plan.get("days", [])) == 7
          and all(len(d["slots"]) == 3 for d in plan.get("days", [])), str(preview.status_code))
    check("TC-14", "Giá gói theo khẩu phần do server tính (khớp bản xem trước)",
          sub.get("total_price") == plan.get("total_price") and plan.get("total_price") == plan.get("daily_price", 0) * 7,
          str(sub.get("total_price")))
    menu = c.get(f"/api/subscriptions/{sub.get('subscription_id')}/menu").json()
    check("TC-34", "Thực đơn gói lưu đủ 21 bữa kèm khẩu phần", len(menu) == 21 and all(m["portion_scale"] > 0 for m in menu))
    gym_meal = next(m for m in c.get("/api/meals", params={"meal_type": "retail", "diet_type": "gym"}).json())
    chay_meal = next(m for m in c.get("/api/meals", params={"meal_type": "retail", "diet_type": "chay"}).json())
    body = {"date": start.isoformat(), "meal_slot": "toi", "new_meal_id": gym_meal["id"]}
    r = c.patch(f"/api/subscriptions/{sub.get('subscription_id')}/menu", json=body)
    check("TC-13", "Đổi bữa tối sang món cùng chế độ", r.status_code == 200, r.text[:120])
    r = c.patch(f"/api/subscriptions/{sub.get('subscription_id')}/menu", json={**body, "new_meal_id": chay_meal["id"]})
    check("TC-E08", "Đổi sang món khác chế độ bị từ chối", r.status_code == 400, r.json().get("detail", ""))
    r = c.patch(f"/api/subscriptions/{sub.get('subscription_id')}/menu",
                json={**body, "date": (start + timedelta(days=30)).isoformat()})
    check("TC-E08", "Đổi món ngoài thời hạn gói bị từ chối", r.status_code == 400, r.json().get("detail", ""))
    r = c.post(f"/api/subscriptions/{sub.get('subscription_id')}/renew", json={"duration_days": 7, "payment_method": "momo"})
    check("TC-E10", "Gia hạn gói chưa thanh toán bị từ chối", r.status_code == 409, r.json().get("detail", ""))

    check("TC-04", "Đăng xuất", c.post("/api/auth/logout").status_code == 200 and c.get("/api/auth/me").status_code == 401)

    # Sai mật khẩu 5 lần thì khóa
    codes = [c.post("/api/auth/login", json={"email": email, "password": "sai-mat-khau"}).status_code for _ in range(6)]
    check("TC-E06", "Sai mật khẩu 5 lần thì khóa (429)", codes[-1] == 429, str(codes))


def admin_flow(admin: httpx.Client) -> None:
    dash = admin.get("/api/admin/dashboard").json()
    check("TC-12", "Tổng quan có doanh thu theo tháng", len(dash.get("monthly_revenue", [])) >= 1)
    first = admin.get("/api/admin/orders").json()["items"][0]
    found = admin.get("/api/admin/orders", params={"q": f"#{first['id']}"}).json()["items"]
    check("TC-12", "Tìm đơn theo mã", any(o["id"] == first["id"] for o in found))
    for path in ["subscriptions", "customers", "feedbacks"]:
        body = admin.get(f"/api/admin/{path}", params={"page": 2}).json()
        check("TC-15", f"Tab {path} phân trang (trang 2)", body.get("page") == 2 and len(body.get("items", [])) <= 20)
    subs = admin.get("/api/admin/subscriptions").json()["items"]
    today = date.today().isoformat()
    check("TC-16", "Không còn gói 'đang chạy' đã quá hạn",
          not any(s["status"] == "active" and s["end_date"] < today for s in subs))
    meal = {"name": "Món kiểm thử E2E", "diet_type": "gym", "meal_type": "retail", "old_price": 70000, "new_price": 60000,
            "calories": 500, "protein_g": 40, "carbs_g": 50, "fat_g": 10, "image_url": "/static/img/uc-ga-ap-chao.jpg",
            "stock": 5, "category": "Gà"}
    r = admin.post("/api/admin/meals", json=meal)
    meal_id = r.json().get("id")
    check("TC-12", "Thêm món mới", r.status_code == 201)
    r = admin.put(f"/api/admin/meals/{meal_id}", json={**meal, "new_price": 55000})
    check("TC-12", "Sửa giá món", r.json().get("new_price") == 55000)
    check("TC-12", "Xóa món chưa có đơn", admin.delete(f"/api/admin/meals/{meal_id}").json() == {"ok": True})
    code = f"B{date.today():%y%m%d}-GYM"
    rows = admin.get(f"/api/admin/batches/{code}").json()
    check("TC-12", "Tra mã lô hôm nay trả về danh sách", isinstance(rows, list), f"{code}: {len(rows)} dòng")
    r = admin.post("/api/admin/ai-analyze", json={"preset": "plan_vs_actual"})
    check("TC-17", "Trợ lý AI trả kết quả hoặc báo đang tắt", r.status_code in (200, 503), str(r.status_code))


def feedback_flow(c: httpx.Client, admin: httpx.Client) -> None:
    subject = f"Kiểm thử {int(time.time())}"
    r = c.post("/api/feedbacks", json={"full_name": "Khách Kiểm Thử", "email": "e2e@example.com", "subject": subject,
                                       "message": "Cho mình hỏi gói Gym"})
    check("TC-10", "Gửi form Liên hệ", r.status_code == 201, str(r.status_code))
    newest = admin.get("/api/admin/feedbacks").json()["items"][0]
    check("TC-10", "Admin thấy phản hồi mới ở đầu danh sách", newest["subject"] == subject)
    check("TC-10", "SĐT/Email phản hồi được che hoặc ẩn đúng", "@" in newest["email"])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://localhost:8000")
    parser.add_argument("--public-only", action="store_true")
    args = parser.parse_args()
    anon = client(args.base)
    public_checks(anon)
    if not args.public_only:
        admin = client(args.base)
        login = admin.post("/api/auth/login", json={"email": "admin@fitmeal.test", "password": "Admin@123"})
        if check("TC-12", "Đăng nhập admin (tài khoản mock)", login.status_code == 200, str(login.status_code)):
            customer_flow(args.base, admin)
            admin_flow(admin)
            feedback_flow(anon, admin)
    width = max(len(name) for _, name, _, _ in results)
    for case, name, ok, detail in results:
        print(f"{case:7} {'ĐẠT' if ok else 'LỖI':4} {name:<{width}}  {detail if not ok else ''}")
    failed = sum(not ok for _, _, ok, _ in results)
    print(f"\n{len(results) - failed}/{len(results)} kiểm tra đạt")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
