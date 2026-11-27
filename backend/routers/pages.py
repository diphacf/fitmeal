"""Trả trang HTML. Website và API chạy chung một địa chỉ nên khi deploy chỉ cần một link."""
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from backend.auth import user_from_request
from backend.database import get_db
from backend.site_config import site_settings

WEB_DIR = Path(__file__).resolve().parents[2] / "web_frontend"
templates = Jinja2Templates(directory=WEB_DIR / "templates")
# scripts/build_static.py đặt lại base và static_demo cho GitHub Pages
templates.env.globals.update(base="", static_demo=False, **site_settings())

router = APIRouter(include_in_schema=False)


def page(template: str):
    def render(request: Request):
        return templates.TemplateResponse(request, template)
    return render


router.add_api_route("/", page("index.html"))
router.add_api_route("/subscription", page("subscription.html"))
router.add_api_route("/cart", page("cart.html"))
router.add_api_route("/login", page("login.html"))
router.add_api_route("/policy", page("policy.html"))
router.add_api_route("/contact", page("contact.html"))


@router.get("/meals/{meal_id}")
def meal_page(request: Request, meal_id: int):
    return templates.TemplateResponse(request, "meal_detail.html", {"meal_id": meal_id})


@router.get("/admin")
def admin_page(request: Request, db: Session = Depends(get_db)):
    user = user_from_request(request, db)
    if user is None:
        return RedirectResponse("/login?next=/admin", status_code=303)
    if user.role != "admin":
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(request, "admin.html")
