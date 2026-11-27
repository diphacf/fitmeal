"""Dựng bản xem trước tĩnh cho GitHub Pages vào thư mục _site/ từ đúng các template của Website.

GitHub Pages chỉ phục vụ file tĩnh nên bản này chỉ có thực đơn, giỏ hàng và trang nội dung.
Đăng nhập, đặt hàng, quản trị chạy ở backend (máy nhóm hoặc Render).
Chạy: python scripts/build_static.py --base /fitmeal-ecommerce
"""
import argparse
import ast
import csv
import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend.site_config import site_settings  # noqa: E402
OUT = ROOT / "_site"


def read_csv(name):
    with open(ROOT / "mock_data" / f"{name}.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def allergen_list() -> list[dict]:
    """Đọc bảng ALLERGENS trong backend/services/nutrition.py bằng ast (không import, vì job Pages chỉ cài jinja2).
    Bản xem trước dùng danh sách này cho bước chọn dị ứng khi đăng ký, khớp với API /api/nutrition/allergens."""
    tree = ast.parse((ROOT / "backend" / "services" / "nutrition.py").read_text(encoding="utf-8"))
    table = next(node.value for node in tree.body if isinstance(node, ast.Assign)
                 and any(getattr(target, "id", "") == "ALLERGENS" for target in node.targets))
    return [{"key": key.value, "label": value.elts[0].value} for key, value in zip(table.keys, table.values)]


def build_catalog() -> dict:
    meals = json.loads((ROOT / "mock_data" / "meals.json").read_text(encoding="utf-8"))
    first_names = {u["id"]: u["full_name"].split()[-1] for u in read_csv("users")}
    paid = {o["id"] for o in read_csv("orders") if o["status"] == "paid"}
    sold = Counter()
    for item in read_csv("order_items"):
        if item["order_id"] in paid:
            sold[int(item["meal_id"])] += int(item["quantity"])

    by_meal = defaultdict(list)
    for review in read_csv("reviews"):
        by_meal[int(review["meal_id"])].append(review)
    reviews = {}
    for meal in meals:
        rows = by_meal[meal["id"]]
        average = round(sum(int(r["rating"]) for r in rows) / len(rows), 1) if rows else None
        meal.update(avg_rating=average, sold=sold[meal["id"]])
        meal.pop("cogs_estimate")  # giá vốn không công khai

        reviews[meal["id"]] = {"avg_rating": average, "reviews": [
            {"id": int(r["id"]), "rating": int(r["rating"]), "comment": r["comment"], "author": first_names[r["user_id"]]}
            for r in rows[-20:]]}
    return {"meals": meals, "reviews": reviews, "allergens": allergen_list()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="/fitmeal-ecommerce", help="đường dẫn gốc của site trên GitHub Pages")
    args = parser.parse_args()

    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / "web_frontend" / "static", OUT / "static")
    env = Environment(loader=FileSystemLoader(ROOT / "web_frontend" / "templates"), autoescape=select_autoescape(["html"]))
    env.globals.update(base=args.base, static_demo=True, **{**site_settings(), "ai_mode": "off"})

    def render(template: str, target: str, **context):
        path = OUT / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(env.get_template(template).render(**context), encoding="utf-8")

    render("index.html", "index.html")
    render("index.html", "404.html")
    for name in ("subscription", "cart", "login", "policy", "contact"):
        render(f"{name}.html", f"{name}.html")  # GitHub Pages tự phục vụ /cart từ cart.html
    catalog = build_catalog()
    for meal in catalog["meals"]:
        render("meal_detail.html", f"meals/{meal['id']}.html", meal_id=meal["id"])

    data_dir = OUT / "static" / "data"
    data_dir.mkdir()
    (data_dir / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
    print(f"Đã dựng {OUT} với {len(catalog['meals'])} món, base={args.base}")


if __name__ == "__main__":
    main()
