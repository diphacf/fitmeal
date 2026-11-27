"""Sinh mock data FITMEAL khớp Bảng 7.3. Seed cố định: ai chạy cũng ra cùng kết quả.

Cách khớp kế hoạch: mỗi tháng tạo gói Subscription tới hết phần tỷ trọng mục tiêu, phần doanh thu còn lại lấp bằng
đơn lẻ tới khi còn thiếu ít hơn một suất. Sau đó nhân unit_cogs với một hệ số để tổng COGS bằng Bảng 7.3.

Chạy: python mock_data/generate_mock_data.py
"""
import csv
import json
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import bcrypt
from faker import Faker

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

from sqlalchemy.dialects import postgresql  # noqa: E402
from sqlalchemy.schema import CreateTable  # noqa: E402

from backend.database import Base  # noqa: E402
from backend import models  # noqa: E402 (đăng ký bảng vào Base.metadata)
from backend.services import nutrition  # noqa: E402 (cùng công thức giá gói với backend)

SEED = 2026
YEAR = 2026  # Tháng 1 trong Bảng 7.3 = 01/2026
TODAY = date(2026, 10, 31)  # cố định để kết quả không đổi theo ngày chạy
SHIPPING_FEE = 15000
PLATFORM_FEE_RATE = 0.18
ADMIN_PASSWORD = b"Admin@123"
DEMO_PASSWORD = b"Demo@123"
# ponytail: salt cố định để seed tái tạo được; chỉ dùng cho tài khoản giả
FIXED_SALT = b"$2b$12$FitmealMockDataSalt12u"

IMG = "/static/img/{}.jpg"
# Thực đơn của team Frontend (ảnh thật trong web_frontend/static/img). Mỗi món gán Chay/Mặn/Gym theo Chương 2.
# (tên, diet, nhóm, giá mới, ảnh, mô tả, protein, carbs, fat, [[nguyên liệu, gam, kcal], ...]); calo = tổng kcal
RETAIL_MEALS = [
    ("Ức gà áp chảo sốt tiêu chanh", "gym", "Gà", 65000, "uc-ga-ap-chao",
     "Ức gà áp chảo ít dầu, sốt tiêu chanh, cơm gạo lứt đen, bông cải, nấm, bắp.", 42, 52, 9,
     [["Ức gà", 150, 165], ["Gạo lứt đen", 120, 150], ["Bông cải xanh", 80, 27], ["Nấm", 60, 13], ["Bắp ngọt", 40, 35],
      ["Cà chua bi", 40, 7], ["Dầu olive", 5, 44], ["Sốt tiêu chanh", 15, 10]]),
    ("Bò xào nấm ít dầu", "gym", "Bò", 69000, "bo-xao-nam",
     "Bò xào nấm và ớt chuông ít dầu, rau xào, cơm trắng, đậu Hà Lan.", 36, 52, 18,
     [["Thịt bò", 140, 210], ["Cơm trắng", 150, 195], ["Nấm", 80, 18], ["Ớt chuông", 60, 18], ["Rau xanh xào", 100, 30],
      ["Đậu Hà Lan", 20, 16], ["Dầu ăn", 5, 45]]),
    ("Gà nướng thảo mộc", "gym", "Gà", 65000, "ga-nuong-thao-moc",
     "Gà nướng thảo mộc, khoai tây nướng, salad và sốt sữa chua không đường.", 38, 34, 17,
     [["Thịt gà", 150, 200], ["Khoai tây nướng", 150, 130], ["Xà lách", 60, 9], ["Cà chua bi", 50, 9],
      ["Sữa chua không đường", 40, 25], ["Dầu olive", 8, 70], ["Thảo mộc", 3, 5]]),
    ("Trứng luộc (2 quả)", "gym", "Món kèm", 15000, "trung-luoc",
     "Trứng gà luộc lòng đào, ăn kèm thêm đạm.", 13, 1, 11, [["Trứng gà", 110, 155], ["Muối", 1, 0]]),
    ("Khoai lang nướng", "chay", "Món kèm", 20000, "khoai-lang",
     "Khoai lang nướng, nguồn tinh bột chậm, ăn kèm bữa chính.", 2, 30, 0, [["Khoai lang", 150, 130]]),
    ("Rau củ luộc", "chay", "Món kèm", 25000, "rau-cu-luoc",
     "Rau củ luộc: cải, cà rốt, bông cải, su su.", 4, 15, 1,
     [["Cải ngọt", 80, 12], ["Cà rốt", 70, 29], ["Bông cải xanh", 60, 20], ["Su su", 60, 12], ["Bông cải trắng", 30, 8]]),
    ("Cơm gà nướng mật ong", "man", "Gà", 59000, "com-ga-mat-ong",
     "Đùi gà nướng mật ong, cơm gạo lứt, bông cải hấp.", 36, 50, 10,
     [["Ức gà", 150, 165], ["Gạo lứt", 120, 150], ["Bông cải", 80, 27], ["Mật ong", 10, 30], ["Dầu olive", 8, 70]]),
    ("Cơm bò xào hành tây", "man", "Bò", 69000, "com-bo-hanh-tay",
     "Thịt bò xào hành tây, cơm trắng, dưa leo.", 32, 50, 24,
     [["Thịt bò", 140, 250], ["Cơm trắng", 150, 195], ["Hành tây", 60, 24], ["Dưa leo", 50, 8], ["Dầu ăn", 10, 90]]),
    ("Cơm cá hồi áp chảo", "gym", "Cá", 89000, "com-ca-hoi",
     "Cá hồi áp chảo, khoai lang nướng, măng tây.", 33, 55, 28,
     [["Cá hồi", 130, 270], ["Khoai lang", 150, 130], ["Măng tây", 80, 16], ["Cơm gạo lứt", 100, 125],
      ["Dầu olive", 10, 99]]),
    ("Cơm đậu hũ sốt cà", "chay", "Chay", 49000, "com-dau-hu-sot-ca",
     "Đậu hũ non sốt cà chua, cơm gạo lứt, rau củ.", 17, 50, 12,
     [["Đậu hũ", 150, 120], ["Cà chua", 100, 18], ["Gạo lứt", 120, 150], ["Nấm", 80, 18], ["Dầu ăn", 8, 72]]),
    ("Salad ức gà trứng", "gym", "Salad", 59000, "salad-uc-ga-trung",
     "Rau xà lách, ức gà, trứng luộc, sốt mè rang.", 37, 9, 21,
     [["Ức gà", 120, 132], ["Xà lách", 100, 15], ["Trứng luộc", 55, 78], ["Cà chua bi", 60, 11], ["Sốt mè", 25, 144]]),
    ("Cơm heo nướng sả", "man", "Heo", 59000, "com-heo-nuong-sa",
     "Thịt heo nướng sả ớt, cơm trắng, dưa chua.", 27, 50, 29,
     [["Thịt heo", 130, 240], ["Cơm trắng", 150, 195], ["Dưa chua", 50, 10], ["Sả ớt", 10, 8], ["Dầu ăn", 14, 127]]),
    ("Cơm tôm rim lá chanh", "man", "Cá", 75000, "com-tom-rim",
     "Tôm rim lá chanh, cơm gạo lứt, su su luộc.", 30, 50, 16,
     [["Tôm", 140, 120], ["Gạo lứt", 120, 150], ["Su su", 100, 19], ["Lá chanh", 5, 2], ["Dầu ăn", 20, 180]]),
    ("Salad đậu gà hummus", "chay", "Chay", 57000, "salad-dau-ga-hummus",
     "Đậu gà, rau củ nướng, hummus, bánh mì pita.", 17, 50, 16,
     [["Đậu gà", 120, 200], ["Hummus", 40, 80], ["Bí ngòi", 80, 14], ["Pita", 30, 80], ["Dầu olive", 4, 36]]),
]
PLANS = {
    "chay": ("Chay", 140000, "Đạm thực vật, nấm, đậu và rau củ theo mùa.", "salad-dau-ga-hummus", (1500, 75, 200, 40)),
    "man": ("Mặn cân bằng", 155000, "Thịt, cá, gia cầm đa dạng, calo tiêu chuẩn.", "com-ga-mat-ong", (1800, 95, 210, 50)),
    "gym": ("Gym", 185000, "Bò, cá hồi, ức gà và tinh bột hấp thụ chậm.", "com-ca-hoi", (2100, 140, 200, 55)),
}
DURATIONS = (7, 14, 30)
# Tỷ lệ COGS thô theo gói: Chay rẻ nhất -> biên gộp tốt nhất. Hệ số theo tháng chỉnh lại tổng cho khớp Bảng 7.3.
COGS_RATE = {"chay": 0.36, "man": 0.41, "gym": 0.43}
SUB_SHARE = {1: 0.42, 2: 0.45, 3: 0.48, 4: 0.52, 5: 0.56}  # từ tháng 6 trở đi: 60%
PLAN_WEIGHTS = {"gym": 0.46, "man": 0.34, "chay": 0.20}
SLOTS = ["07:00-08:00", "11:00-12:00", "17:00-18:00"]
REVIEW_GOOD = [
    "Món ngon, vừa miệng và giao đúng giờ.", "Khẩu phần đủ no, nhiều đạm.", "Rau tươi, sốt nêm vừa phải.",
    "Ăn nhẹ bụng, hợp để giữ dáng.", "Hộp bã mía sạch sẽ, đóng gói cẩn thận.", "Sẽ đặt lại lần nữa.",
]
REVIEW_BAD = ["Hơi nhạt so với khẩu vị của mình.", "Giao trễ khoảng 20 phút.", "Cơm hơi khô, cần cải thiện."]
FEEDBACK_SUBJECTS = ["Tư vấn chế độ ăn giảm cân", "Hỏi về gói Gym", "Đổi giờ giao hàng", "Góp ý về món chay"]


def month_range(month: int) -> tuple[date, date]:
    start = date(YEAR, month, 1)
    return start, (date(YEAR, month + 1, 1) if month < 12 else date(YEAR + 1, 1, 1)) - timedelta(days=1)


def build_meals(rng):
    meals = []
    for name, diet, category, price, photo, desc, protein, carbs, fat, ingredients in RETAIL_MEALS:
        meals.append(dict(
            id=len(meals) + 1, name=name, diet_type=diet, meal_type="retail",
            old_price=-(-price * 115 // 100000) * 1000, new_price=price, cogs_estimate=round(price * COGS_RATE[diet]),
            calories=sum(row[2] for row in ingredients), protein_g=protein, carbs_g=carbs, fat_g=fat,
            image_url=IMG.format(photo), description=desc, stock=rng.randint(40, 150), category=category,
            ingredients=json.dumps(ingredients, ensure_ascii=False),
        ))
    # 1 món hết hàng + 3 món sắp hết để demo cảnh báo stock < 10
    for meal, stock in zip(rng.sample(meals, 4), (0, 4, 6, 9)):
        meal["stock"] = stock
    for diet, (label, daily, desc, photo, (cal, protein, carbs, fat)) in PLANS.items():
        for days in DURATIONS:
            price = daily * days
            meals.append(dict(
                id=len(meals) + 1, name=f"Gói {label} {days} ngày", diet_type=diet, meal_type="subscription",
                old_price=(daily + 10000) * days, new_price=price, cogs_estimate=round(price * COGS_RATE[diet]),
                calories=cal, protein_g=protein, carbs_g=carbs, fat_g=fat, image_url=IMG.format(photo),
                description=f"3 bữa mỗi ngày trong {days} ngày. {desc}", stock=999, category="Gói", ingredients="",
            ))
    return meals


def body_profile(rng, segment):
    """Thể trạng mô phỏng theo nhóm khách, để giá gói của từng khách khác nhau như trên website."""
    sex = rng.choice(("male", "female"))
    height = rng.randint(165, 182) if sex == "male" else rng.randint(150, 168)
    bmi = rng.uniform(19, 27)
    activity, goal = {
        "gym": (rng.choice(("active", "very_active")), rng.choice(("bulking", "bulking", "keep_fit", "cutting"))),
        "office": (rng.choice(("sedentary", "light")), rng.choice(("cutting", "keep_fit"))),
        "student": (rng.choice(("light", "moderate")), "keep_fit"),
    }[segment]
    return dict(height_cm=height, weight_kg=round(bmi * (height / 100) ** 2, 1), age=rng.randint(19, 40), sex=sex,
                activity_level=activity, goal=goal)


def build_users(fake, rng, password_hash, demo_hash):
    users = [dict(
        id=1, email="admin@fitmeal.test", password_hash=password_hash, full_name="Quản trị viên FITMEAL",
        phone="0900000001", address="Bếp trung tâm FITMEAL, TP. Hồ Chí Minh", role="admin", segment="other",
        loyalty_points=0, privacy_consent_at="2026-01-01 08:00:00", failed_login_count=0, locked_until="",
        created_at="2026-01-01 08:00:00", **dict.fromkeys(("height_cm", "weight_kg", "age", "sex", "activity_level", "goal"), ""),
    )]
    for i in range(2, 301):
        created = datetime(YEAR, 1, 1, 8) + timedelta(days=rng.randint(0, 280), minutes=rng.randint(0, 800))
        users.append(dict(
            id=i, email="demo@fitmeal.test" if i == 2 else f"khach{i}@fitmeal.test",
            password_hash=demo_hash, full_name=fake.name(), phone=f"09{rng.randint(10000000, 99999999)}",
            address=f"{rng.randint(1, 300)} {fake.street_name()}, Quận {rng.randint(1, 12)}, TP. Hồ Chí Minh",
            role="customer", segment=rng.choices(("office", "gym", "student"), (50, 30, 20))[0], loyalty_points=0,
            privacy_consent_at=str(created), failed_login_count=0, locked_until="", created_at=str(created),
        ))
        users[-1].update(body_profile(rng, users[-1]["segment"]))
    return users


class Builder:
    def __init__(self, rng, meals, users):
        self.rng, self.users = rng, users
        self.retail = {d: [m for m in meals if m["meal_type"] == "retail" and m["diet_type"] == d] for d in PLANS}
        self.packages = {(m["diet_type"], int(m["name"].split()[-2])): m for m in meals if m["meal_type"] == "subscription"}
        self.orm = {m["id"]: models.Meal(**{**m, "ingredients": json.loads(m["ingredients"]) if m["ingredients"] else None})
                    for m in meals}
        self.quotes: dict[tuple, int] = {}
        self.customers = users[1:]
        self.subs, self.orders, self.items = [], [], []
        self.paid_by_user: dict[int, int] = {}

    def daily_price(self, user, plan, days):
        """Giá mỗi ngày của gói theo thể trạng khách, bằng đúng hàm backend dùng (nutrition.plan_price)."""
        key = (user["id"], plan, days)
        if key not in self.quotes:
            daily = nutrition.targets(*(user[f] for f in nutrition.PROFILE_FIELDS))
            package = self.orm[self.packages[(plan, days)]["id"]]
            meals = [self.orm[m["id"]] for m in self.retail[plan] if m["category"] != "Món kèm"]  # như diet_meals
            self.quotes[key] = nutrition.plan_price(package, meals, daily, days)[0]
        return self.quotes[key]

    def add_order(self, *, user, when, order_type, lines, channel="website", sub_id=None, method=None, status="paid",
                  unit_price=None):
        """lines = [(meal, quantity)]. Trả về order_id; doanh thu của đơn = tổng quantity × đơn giá.
        unit_price: giá gói theo thể trạng (đơn gói chỉ có một dòng); món lẻ dùng new_price."""
        rng = self.rng
        order_id = len(self.orders) + 1
        price_of = (lambda m: unit_price) if unit_price else (lambda m: m["new_price"])
        subtotal = sum(price_of(m) * q for m, q in lines)
        coupon = "FITMEAL10" if order_type == "retail" and channel == "website" and rng.random() < 0.12 else ""
        discount = round(subtotal * 0.10) if coupon else 0
        shipping = SHIPPING_FEE if order_type == "retail" and channel == "website" else 0
        platform = round(subtotal * PLATFORM_FEE_RATE) if channel != "website" else 0
        method = method or rng.choices(("momo", "vnpay", "bank_transfer", "cod"), (40, 20, 15, 25))[0]
        age = (TODAY - when.date()).days
        fulfillment = "delivered" if status == "paid" and age > 1 else "confirmed"
        self.orders.append(dict(
            id=order_id, user_id=user["id"], subscription_id=sub_id or "", order_type=order_type, sales_channel=channel,
            total_price=subtotal + shipping - discount, discount_amount=discount, coupon_code=coupon,
            shipping_fee=shipping, platform_fee=platform, status=status, fulfillment_status=fulfillment,
            payment_method=method, payment_ref=f"MOCK{order_id:06d}" if status == "paid" else "",
            delivery_address=user["address"], delivery_time_slot=rng.choice(SLOTS), created_at=str(when),
        ))
        for meal, quantity in lines:
            self.items.append(dict(
                id=len(self.items) + 1, order_id=order_id, meal_id=meal["id"], quantity=quantity,
                unit_price=price_of(meal), unit_cogs=round(price_of(meal) * COGS_RATE[meal["diet_type"]]),
                batch_code=f"B{when:%y%m%d}-{meal['diet_type'].upper()}",
            ))
        if status == "paid":
            self.paid_by_user[user["id"]] = self.paid_by_user.get(user["id"], 0) + subtotal
        return order_id

    def random_time(self, month):
        first, last = month_range(month)
        day = first + timedelta(days=self.rng.randint(0, (last - first).days))
        return datetime(day.year, day.month, day.day, self.rng.randint(6, 21), self.rng.randint(0, 59))

    def add_subscription(self, month, status="paid"):
        rng = self.rng
        first, last = month_range(month)
        previous = [s for s in self.subs if first <= s["end_date"] <= last and not s.get("renewed")
                    and s["status"] != "cancelled"]
        if previous and rng.random() < 0.45:  # gia hạn gói cũ
            prev = rng.choice(previous)
            prev["renewed"] = True
            plan, renewed_from = prev["plan_type"], prev["id"]
            user = self.users[prev["user_id"] - 1]
            start = min(prev["end_date"] + timedelta(days=1), last)
        else:
            plan, renewed_from = rng.choices(list(PLAN_WEIGHTS), PLAN_WEIGHTS.values())[0], ""
            user = rng.choice(self.customers)
            start = self.random_time(month).date()
        days = rng.choices(DURATIONS, (70, 22, 8))[0]
        daily = self.daily_price(user, plan, days)
        end = start + timedelta(days=days - 1)
        when = datetime(start.year, start.month, start.day, rng.randint(6, 21), rng.randint(0, 59))
        sub_status = "cancelled" if status != "paid" else ("active" if end >= TODAY else "completed")
        sub_id = len(self.subs) + 1
        method = rng.choice(("momo", "vnpay", "bank_transfer"))
        self.subs.append(dict(
            id=sub_id, user_id=user["id"], plan_type=plan, duration_days=days, daily_price=daily,
            total_price=daily * days, start_date=start, end_date=end, delivery_time_slot=rng.choice(SLOTS),
            status=sub_status, payment_method=method, renewed_from_id=renewed_from, created_at=str(when),
        ))
        package = self.packages[(plan, days)]
        self.add_order(user=user, when=when, order_type="subscription", lines=[(package, 1)], sub_id=sub_id,
                       method=method, status=status, unit_price=daily * days)
        return daily * days

    def add_retail(self, month, remaining, status="paid"):
        rng = self.rng
        channel = rng.choices(("website", "grabfood", "shopeefood"), (70, 18, 12))[0]
        lines = []
        for _ in range(rng.randint(1, 3)):
            diet = rng.choices(("gym", "man", "chay"), (45, 35, 20))[0]
            meal = rng.choice([m for m in self.retail[diet] if m not in (x for x, _ in lines)])
            quantity = rng.randint(1, 3)
            while quantity and sum(m["new_price"] * q for m, q in lines) + meal["new_price"] * quantity > remaining:
                quantity -= 1
            if quantity:
                lines.append((meal, quantity))
        if not lines:
            return 0
        self.add_order(user=rng.choice(self.customers), when=self.random_time(month), order_type="retail",
                       lines=lines, channel=channel, status=status)
        return sum(m["new_price"] * q for m, q in lines)

    def build_month(self, month, revenue):
        rng = self.rng
        cheapest = min(m["new_price"] for rows in self.retail.values() for m in rows)
        sub_target = revenue * SUB_SHARE.get(month, 0.60)
        sub_done = 0
        while sub_target - sub_done >= 1176000:  # gói 7 ngày đắt nhất có thể: 150% × 7 × 140.000đ
            sub_done += self.add_subscription(month)
        remaining = revenue - sub_done
        while remaining >= cheapest:
            sold = self.add_retail(month, remaining)
            if not sold:  # phần dư nhỏ hơn suất vừa bốc thử
                sold = self.add_retail(month, remaining)
                if not sold:
                    break
            remaining -= sold
        # Đơn hủy/chưa thanh toán: không tính doanh thu, để test đúng quy ước status='paid'
        for _ in range(rng.randint(15, 25)):
            self.add_retail(month, 10**9, status=rng.choice(("cancelled", "pending")))
        self.add_subscription(month, status="cancelled")


def scale_cogs(orders, items, plan):
    """Chỉnh unit_cogs theo tháng để SUM(quantity × unit_cogs) khớp chi phí biến đổi Bảng 7.3."""
    month_of = {o["id"]: int(o["created_at"][5:7]) for o in orders}
    paid = {o["id"] for o in orders if o["status"] == "paid"}
    raw: dict[int, int] = {}
    for it in items:
        if it["order_id"] in paid:
            month = month_of[it["order_id"]]
            raw[month] = raw.get(month, 0) + it["quantity"] * it["unit_cogs"]
    for it in items:
        month = month_of[it["order_id"]]
        it["unit_cogs"] = round(it["unit_cogs"] * plan[month]["planned_variable_cost"] / raw[month])


def build_reviews(rng, users, meals):
    retail = [m for m in meals if m["meal_type"] == "retail"]
    reviews = []
    for i in range(1, 521):
        rating = rng.choices((5, 4, 3, 2), (55, 30, 11, 4))[0]
        when = datetime(YEAR, 1, 15) + timedelta(days=rng.randint(0, 280), minutes=rng.randint(0, 900))
        reviews.append(dict(
            id=i, user_id=rng.choice(users[1:])["id"], meal_id=rng.choice(retail)["id"], rating=rating,
            comment=rng.choice(REVIEW_GOOD if rating >= 4 else REVIEW_BAD), created_at=str(when),
        ))
    return reviews


def build_feedbacks(fake, rng):
    return [dict(
        id=i, full_name=fake.name(), email=f"lienhe{i}@fitmeal.test", phone="", subject=rng.choice(FEEDBACK_SUBJECTS),
        message="Mình cần FITMEAL tư vấn thêm, nhờ gọi lại giúp.", status=rng.choice(("new", "replied")),
        created_at=str(datetime(YEAR, 2, 1) + timedelta(days=rng.randint(0, 260), minutes=rng.randint(0, 900))),
    ) for i in range(1, 131)]


COUPONS = [
    dict(code="FITMEAL10", discount_percent=10, max_uses=100000, used_count=0, first_order_only=False, expires_at=""),
    dict(code="WELCOME20", discount_percent=20, max_uses=1000, used_count=0, first_order_only=True, expires_at=""),
    dict(code="HETHAN", discount_percent=15, max_uses=100, used_count=0, first_order_only=False,
         expires_at="2026-01-31 23:59:59"),
    dict(code="HETLUOT", discount_percent=15, max_uses=5, used_count=5, first_order_only=False, expires_at=""),
]


def write_csv(name, rows):
    with open(ROOT / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def sql_value(column, value):
    if value == "" or value is None:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, int):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def write_seed_sql(tables):
    """DDL sinh từ models.py nên không lệch với backend."""
    out = ["-- Sinh tự động bởi generate_mock_data.py. CHỈ chạy trên DB dev/test: file này DROP toàn bộ bảng.", ""]
    for table in reversed(Base.metadata.sorted_tables):
        out.append(f"DROP TABLE IF EXISTS {table.name} CASCADE;")
    for table in Base.metadata.sorted_tables:
        out.append(str(CreateTable(table).compile(dialect=postgresql.dialect())).strip() + ";")
    for name, rows in tables.items():
        columns = [c.name for c in Base.metadata.tables[name].columns if c.name in rows[0]]
        for start in range(0, len(rows), 500):
            values = ",\n".join("(" + ",".join(sql_value(c, r[c]) for c in columns) + ")" for r in rows[start:start + 500])
            out.append(f"INSERT INTO {name} ({','.join(columns)}) VALUES\n{values};")
        if name != "coupons":
            out.append(f"SELECT setval(pg_get_serial_sequence('{name}','id'), (SELECT MAX(id) FROM {name}));")
    (ROOT / "seed.sql").write_text("\n".join(out) + "\n", encoding="utf-8")


def expected_kpis(orders, items, subs, meals, plan):
    paid = {o["id"]: o for o in orders if o["status"] == "paid"}
    meal_by_id = {m["id"]: m for m in meals}
    monthly = {m: dict(total_revenue=0, subscription_revenue=0, retail_revenue=0, variable_cost_cogs=0) for m in range(1, 11)}
    by_diet: dict[str, int] = {}
    for it in items:
        order = paid.get(it["order_id"])
        if not order:
            continue
        month = monthly[int(order["created_at"][5:7])]
        revenue = it["quantity"] * it["unit_price"]
        month["total_revenue"] += revenue
        month[f"{order['order_type']}_revenue"] += revenue
        month["variable_cost_cogs"] += it["quantity"] * it["unit_cogs"]
        diet = meal_by_id[it["meal_id"]]["diet_type"]
        by_diet[diet] = by_diet.get(diet, 0) + revenue
    for month, row in monthly.items():
        row["fixed_cost"] = plan[month]["planned_fixed_cost"]
        row["net_profit"] = row["total_revenue"] - row["variable_cost_cogs"] - row["fixed_cost"]
    total = sum(r["total_revenue"] for r in monthly.values())
    sub_total = sum(r["subscription_revenue"] for r in monthly.values())
    late = [monthly[m] for m in range(6, 11)]
    active = {p: sum(1 for s in subs if s["status"] == "active" and s["plan_type"] == p) for p in PLANS}
    kept = [s for s in subs if s["status"] != "cancelled"]
    return {
        "note": "Dữ liệu mô phỏng. Doanh thu = quantity × unit_price của đơn paid, không gồm shipping_fee/platform_fee.",
        "counts": dict(meals=len(meals), orders=len(orders), order_items=len(items), subscriptions=len(subs)),
        "monthly": {str(k): v for k, v in monthly.items()},
        "total_revenue": total,
        "total_net_profit": sum(r["net_profit"] for r in monthly.values()),
        "subscription_pct": round(100 * sub_total / total, 2),
        "subscription_pct_month_6_10": round(
            100 * sum(r["subscription_revenue"] for r in late) / sum(r["total_revenue"] for r in late), 2),
        "revenue_by_diet": by_diet,
        "platform_fee_total": sum(o["platform_fee"] for o in paid.values()),
        "shipping_fee_total": sum(o["shipping_fee"] for o in paid.values()),
        "active_subscriptions": active,
        "daily_meals_to_cook": sum(active.values()) * 3,
        "renewal_rate_pct": round(100 * sum(1 for s in kept if s["renewed_from_id"]) / len(kept), 2),
        "low_stock_meal_ids": sorted(m["id"] for m in meals if m["stock"] < 10),
        "waste_rate_pct_assumption": 3.2,
    }


def main():
    rng = random.Random(SEED)
    Faker.seed(SEED)
    fake = Faker("vi_VN")
    with open(ROOT / "plan_monthly_targets.csv", encoding="utf-8") as f:
        plan = {int(r["month"]): {k: int(v) for k, v in r.items()} for r in csv.DictReader(f)}

    meals = build_meals(rng)
    users = build_users(fake, rng, bcrypt.hashpw(ADMIN_PASSWORD, FIXED_SALT).decode(),
                        bcrypt.hashpw(DEMO_PASSWORD, FIXED_SALT).decode())
    builder = Builder(rng, meals, users)
    for month in range(1, 11):
        builder.build_month(month, plan[month]["planned_revenue"])
    scale_cogs(builder.orders, builder.items, plan)
    for user in users:
        user["loyalty_points"] = builder.paid_by_user.get(user["id"], 0) // 10000

    reviews = build_reviews(rng, users, meals)
    feedbacks = build_feedbacks(fake, rng)
    tables = dict(users=users, meals=meals, coupons=COUPONS, subscriptions=builder.subs, orders=builder.orders,
                  order_items=builder.items, reviews=reviews, feedbacks=feedbacks)
    for name, rows in tables.items():
        write_csv(name, rows)
    catalog = [{**m, "ingredients": json.loads(m["ingredients"]) if m["ingredients"] else None} for m in meals]
    (ROOT / "meals.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    write_seed_sql(tables)
    kpis = expected_kpis(builder.orders, builder.items, builder.subs, meals, plan)
    (ROOT / "expected_kpis.json").write_text(json.dumps(kpis, ensure_ascii=False, indent=2), encoding="utf-8")
    print({k: len(v) for k, v in tables.items()})


if __name__ == "__main__":
    main()
