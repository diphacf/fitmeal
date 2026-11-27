"""Dinh dưỡng cá nhân: nhu cầu mỗi ngày, dị ứng, xơ ước tính, tinh chỉnh khẩu phần. Nguồn duy nhất cho mọi công thức.

Công thức và giả định ghi ở docs/DECISIONS.md. Mọi số tính ở server, client chỉ gửi mục tiêu."""
import re
import unicodedata

from fastapi import HTTPException

from backend.models import Meal

ACTIVITY_FACTOR = {"sedentary": 1.2, "light": 1.375, "moderate": 1.55, "active": 1.725, "very_active": 1.9}
GOAL_KCAL = {"bulking": 1.15, "cutting": 0.80, "keep_fit": 1.0}
GOAL_PROTEIN_PER_KG = {"bulking": 2.0, "cutting": 2.2, "keep_fit": 1.6}
GOAL_FAT_SHARE = {"bulking": 0.25, "cutting": 0.25, "keep_fit": 0.30}
SLOT_SHARE = {"sang": 0.25, "trua": 0.40, "toi": 0.35}
PROFILE_FIELDS = ("height_cm", "weight_kg", "age", "sex", "activity_level", "goal")


def targets(height_cm: int, weight_kg: float, age: int, sex: str, activity_level: str, goal: str) -> dict:
    """Nhu cầu mỗi ngày: BMR Mifflin-St Jeor -> TDEE -> điều chỉnh theo mục tiêu."""
    bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + (5 if sex == "male" else -161)
    tdee = bmr * ACTIVITY_FACTOR[activity_level]
    kcal = max(1200, round(tdee * GOAL_KCAL[goal] / 10) * 10)
    protein = round(weight_kg * GOAL_PROTEIN_PER_KG[goal])
    fat = round(kcal * GOAL_FAT_SHARE[goal] / 9)
    carbs = max(50, round((kcal - 4 * protein - 9 * fat) / 4))
    return {"calories": kcal, "protein_g": protein, "carbs_g": carbs, "fiber_g": max(25, round(14 * kcal / 1000)),
            "fat_g": fat, "bmr": round(bmr, 2), "tdee": round(tdee)}


def profile_targets(person) -> dict | None:
    """Nhận User hoặc UserOut; hồ sơ chưa đủ 6 chỉ số thì trả None."""
    values = [getattr(person, f) for f in PROFILE_FIELDS]
    return None if None in values else targets(*values)


def scaled(daily: dict, share: float) -> dict:
    """Một phần của nhu cầu ngày (một bữa)."""
    return {"calories": round(daily["calories"] * share), "protein_g": round(daily["protein_g"] * share),
            "carbs_g": round(daily["carbs_g"] * share), "fiber_g": round(daily["fiber_g"] * share, 1),
            "fat_g": round(daily["fat_g"] * share)}


def slot_targets(daily: dict) -> dict:
    return {slot: scaled(daily, share) for slot, share in SLOT_SHARE.items()}


def require_targets(user) -> dict:
    daily = profile_targets(user)
    if daily is None:
        raise HTTPException(409, "Hãy cập nhật chỉ số cơ thể trong Tài khoản trước khi đặt gói")
    return daily


# ---------- Khớp từ khóa theo ranh giới từ: "cá" khớp "Cá hồi" nhưng không khớp "Cà chua" hay "các" ----------
def keywords(words: str) -> re.Pattern:
    return re.compile(r"(?<!\w)(?:" + "|".join(re.escape(w) for w in words.split(",")) + r")(?!\w)")


def norm(name: str) -> str:
    return unicodedata.normalize("NFC", name).lower()


# ---------- Dị ứng ----------
ALLERGENS = {  # key: (nhãn, từ khóa)
    "shellfish": ("Tôm, cua, mực", keywords("tôm,cua,mực,nghêu,sò")),
    "fish": ("Cá", keywords("cá")),
    "egg": ("Trứng", keywords("trứng")),
    "milk": ("Sữa và chế phẩm sữa", keywords("sữa,phô mai,bơ sữa")),
    "soy": ("Đậu nành, đậu hũ", keywords("đậu hũ,đậu nành,tàu hũ,nước tương")),
    "sesame": ("Mè (vừng)", keywords("mè,vừng,hummus")),
    "gluten": ("Gluten (lúa mì)", keywords("pita,bánh mì,mì,lúa mì")),
    "peanut": ("Đậu phộng", keywords("đậu phộng,lạc")),
    "tree_nut": ("Các loại hạt", keywords("hạt điều,hạnh nhân,óc chó")),
}


def ingredient_names(meal: Meal) -> list[str]:
    return [norm(row[0]) for row in meal.ingredients or []]


def meal_allergens(meal: Meal) -> list[str]:
    names = ingredient_names(meal)
    return [key for key, (_, pattern) in ALLERGENS.items() if any(pattern.search(n) for n in names)]


def allergy_labels(keys) -> list[str]:
    return [ALLERGENS[k][0] for k in keys or [] if k in ALLERGENS]


def allergen_conflict(meal: Meal, user) -> str | None:
    """Nhãn dị ứng đầu tiên của khách mà món có chứa; không có thì None."""
    mine = set(user.allergies or [])
    return next((ALLERGENS[k][0] for k in meal_allergens(meal) if k in mine), None)


def reject_allergen(meal: Meal, user) -> None:
    if label := allergen_conflict(meal, user):
        raise HTTPException(400, f"Món {meal.name} có {label}, thuộc danh sách dị ứng của bạn")


# ---------- Xơ ước tính (bảng món không có cột xơ), g xơ / 100 g nguyên liệu: quy tắc đầu tiên khớp được dùng ----------
VEG = "rau,xà lách,cải,bông cải,su su,bí,măng tây,nấm,cà rốt,ớt chuông,hành,dưa leo,đậu hà lan"
FIBER_RULES = [(keywords(w), rate) for w, rate in [
    (VEG, 2.5), ("gạo lứt", 1.8), ("cơm trắng", 0.4), ("khoai lang", 3.0), ("khoai tây", 2.2), ("đậu gà,hummus", 6.0),
    ("đậu hũ", 1.0), ("pita", 2.0), ("bắp", 2.7), ("cà chua", 1.2)]]


def meal_fiber(meal: Meal) -> float:
    total = 0.0
    for name, grams, _kcal in meal.ingredients or []:
        rate = next((r for pattern, r in FIBER_RULES if pattern.search(norm(name))), 0)
        total += grams * rate / 100
    return round(total, 1)


# ---------- Nhóm nguyên liệu và tinh chỉnh khẩu phần ----------
GROUP_LABELS = {"protein": "Đạm (thịt, cá, đậu hũ, trứng)", "carb": "Tinh bột", "veg": "Rau củ", "fat": "Dầu"}
GROUP_RULES = [  # thứ tự quan trọng: "dầu" xét trước; còn lại là "other" (sốt, gia vị...) giữ nguyên
    ("fat", keywords("dầu")),
    ("protein", keywords("ức gà,thịt gà,thịt bò,thịt heo,cá,tôm,đậu hũ,trứng")),
    ("carb", keywords("cơm,gạo,khoai,pita,đậu gà,hummus,bắp")),
    ("veg", keywords(VEG + ",cà chua")),
]
# Mật độ mỗi gam: (đạm, tinh bột, béo, xơ)
DENSITY = {"protein": (.26, 0, .05, 0), "carb": (.03, .26, .01, .015), "veg": (.02, .05, .003, .025), "fat": (0, 0, 1, 0)}
MACRO_OF = {"protein": 0, "carb": 1, "fat": 2, "veg": 3}  # nhóm nào quyết định chỉ số nào
LIMITS = {"protein": (.5, 2.0), "carb": (.5, 2.0), "veg": (.5, 3.0), "fat": (0, 3.0)}
UNIT_COST = {"protein": 150, "carb": 30, "veg": 40, "fat": 60}  # đ/g nguyên liệu đã nấu
LABOUR = 3000
MACRO_NAMES = [("protein_g", "đạm"), ("carbs_g", "tinh bột"), ("fiber_g", "xơ"), ("fat_g", "béo")]


def meal_groups(meal: Meal) -> tuple[dict, float]:
    """Trả (gam theo nhóm, tinh bột của phần 'other' = kcal/4)."""
    grams = dict.fromkeys(GROUP_LABELS, 0.0)
    other_carbs = 0.0
    for name, g, kcal in meal.ingredients or []:
        key = next((k for k, pattern in GROUP_RULES if pattern.search(norm(name))), None)
        if key:
            grams[key] += g
        else:
            other_carbs += kcal / 4
    return grams, other_carbs


def raw_macros(grams: dict, other_carbs: float) -> list[float]:
    """[đạm, tinh bột, béo, xơ] chưa hiệu chỉnh."""
    raw = [sum(grams[k] * DENSITY[k][i] for k in grams) for i in range(4)]
    raw[1] += other_carbs
    return raw


def ceil_1000(amount: float) -> int:
    return -(-round(amount) // 1000) * 1000


def customize(meal: Meal, goal: dict) -> dict:
    """Đổi lượng nguyên liệu để sát mục tiêu (calories, protein_g, carbs_g, fiber_g, fat_g), kèm giá mới.

    Kết quả có thêm 'cogs' (giá vốn): chỉ dùng nội bộ, router không trả ra client."""
    if not meal.ingredients:
        raise HTTPException(400, "Món này chưa có bảng nguyên liệu để tinh chỉnh")
    base, other_carbs = meal_groups(meal)
    stated = [meal.protein_g, meal.carbs_g, meal.fat_g, meal_fiber(meal)]
    base_raw = raw_macros(base, other_carbs)
    # Hiệu chỉnh để khẩu phần chuẩn ra đúng số trên thực đơn
    k = [s / r if r else 1 for s, r in zip(stated, base_raw, strict=True)]
    wanted = [goal["protein_g"], goal["carbs_g"], goal["fat_g"], goal["fiber_g"]]

    grams = dict(base)
    for _ in range(5):  # lặp cố định: mỗi nhóm giải theo chỉ số của nó, nhóm khác giữ nguyên
        for key, i in MACRO_OF.items():
            if not base[key]:
                continue
            raw = raw_macros(grams, other_carbs)[i]
            need = wanted[i] / k[i] - (raw - grams[key] * DENSITY[key][i])
            low, high = LIMITS[key]
            grams[key] = min(max(need / DENSITY[key][i], low * base[key]), high * base[key])
    grams = {key: round(g) for key, g in grams.items()}

    protein, carbs, fat, fiber = (v * c for v, c in zip(raw_macros(grams, other_carbs), k, strict=True))
    protein, carbs, fat = round(protein), round(carbs), round(fat)
    fiber = round(fiber, 1)
    kcal = 4 * protein + 4 * carbs + 9 * fat
    achieved = {"calories": kcal, "protein_g": protein, "carbs_g": carbs, "fiber_g": fiber, "fat_g": fat}

    warnings = []
    for field, name in MACRO_NAMES:
        if goal[field] and abs(achieved[field] - goal[field]) / goal[field] > 0.15:
            word = "chỉ đạt tối đa" if achieved[field] < goal[field] else "không giảm được dưới"
            warnings.append(f"Món này {word} {achieved[field]:g} g {name}")
    if abs(kcal - goal["calories"]) / goal["calories"] > 0.10:
        warnings.append(f"Calo đạt {kcal} kcal, lệch so với {goal['calories']} kcal bạn nhập vì các chỉ số "
                        "đạm/tinh bột/béo quyết định calo")

    # Giá = giá chuẩn + phần nguyên liệu thêm/bớt (tính với biên lãi 40%) + phí tinh chỉnh khi khẩu phần thật sự đổi.
    # Sàn: không thấp hơn giá vốn / 0,6 (luôn lãi ít nhất 40%) và không dưới 80% giá chuẩn.
    delta = sum((grams[key] - base[key]) * UNIT_COST[key] for key in base)
    changed = any(abs(grams[key] - base[key]) >= 5 for key in base)
    labour = LABOUR if changed else 0
    cogs = round(meal.cogs_estimate + delta + labour)
    price = ceil_1000(max(meal.new_price + (delta + labour) / 0.6, cogs / 0.6, meal.new_price * 0.8))
    return {
        "meal_id": meal.id,
        "groups": [{"key": key, "label": GROUP_LABELS[key], "base_g": round(base[key]), "grams": grams[key]}
                   for key in GROUP_LABELS if base[key]],
        "nutrition": achieved, "targets": goal, "price": price, "standard_price": meal.new_price, "warnings": warnings,
        "summary": f"Tinh chỉnh: {kcal} kcal · Đạm {protein} g · Tinh bột {carbs} g · Xơ {fiber:g} g · Béo {fat} g",
        "cogs": cogs,
    }


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


# ---------- Giá gói định kỳ theo lượng nguyên liệu (chỉ gói, món lẻ giữ giá) ----------
PLAN_PRICE_LIMITS = (0.8, 1.5)  # giá gói cá nhân nằm trong 80–150% giá gói chuẩn


def package_targets(package: Meal) -> dict:
    """Thể trạng mẫu của gói: khẩu phần chuẩn in trên trang Gói định kỳ."""
    kcal = package.calories
    return {"calories": kcal, "protein_g": package.protein_g, "carbs_g": package.carbs_g,
            "fiber_g": max(25, round(14 * kcal / 1000)), "fat_g": package.fat_g}


def fit_meal(meal: Meal, goal: dict) -> dict:
    """Tinh chỉnh một bữa của gói. Món chưa có bảng nguyên liệu thì co giãn cả suất theo calo."""
    if meal.ingredients:
        return customize(meal, goal)
    scale = clamp(goal["calories"] / meal.calories, 0.5, 2.5)
    return {"groups": [], "cogs": round(meal.cogs_estimate * scale), "nutrition": {
        "calories": round(meal.calories * scale), "protein_g": round(meal.protein_g * scale),
        "carbs_g": round(meal.carbs_g * scale), "fiber_g": round(meal_fiber(meal) * scale, 1),
        "fat_g": round(meal.fat_g * scale)}}


def plan_menu(meals: list[Meal], daily: dict, days: int) -> tuple[list[list[tuple[str, Meal, dict]]], int]:
    """Thực đơn xoay vòng 3 bữa/ngày, mỗi bữa tinh chỉnh nguyên liệu theo nhu cầu; trả (các ngày, tổng giá vốn)."""
    goals = slot_targets(daily)
    cache: dict[tuple[int, str], dict] = {}
    menu, cogs = [], 0
    for d in range(days):
        day = []
        for s, slot in enumerate(SLOT_SHARE):
            meal = meals[(d * 3 + s) % len(meals)]  # hai bữa liền kề không trùng món khi có từ 2 món
            fit = cache.get((meal.id, slot)) or cache.setdefault((meal.id, slot), fit_meal(meal, goals[slot]))
            day.append((slot, meal, fit))
            cogs += fit["cogs"]
        menu.append(day)
    return menu, cogs


def plan_price(package: Meal, meals: list[Meal], daily: dict, days: int) -> tuple[int, int, list]:
    """Giá gói = giá chuẩn + (giá vốn nguyên liệu theo khẩu phần của khách − giá vốn khẩu phần chuẩn) / 0,6.

    Khách đúng thể trạng mẫu trả đúng giá chuẩn; cần nhiều đạm, tinh bột hơn thì trả thêm theo lượng nguyên liệu.
    Trả (giá mỗi ngày, giá vốn gói, thực đơn)."""
    menu, cogs = plan_menu(meals, daily, days)
    _, ref_cogs = plan_menu(meals, package_targets(package), days)
    low, high = PLAN_PRICE_LIMITS
    total = clamp(package.new_price + (cogs - ref_cogs) / 0.6, package.new_price * low, package.new_price * high)
    return ceil_1000(total / days), round(package.cogs_estimate + cogs - ref_cogs), menu

