"""Thông tin hiển thị trên Website (chân trang, bản đồ, Trợ lý). Sửa trong .env, không sửa code.
Không import FastAPI ở đây để scripts/build_static.py dùng chung được."""
import os


def site_settings() -> dict:
    return {
        "kitchen_address": os.getenv("KITCHEN_ADDRESS", "Bếp trung tâm FITMEAL, Quận 1, TP. Hồ Chí Minh"),
        # Google Maps > Chia sẻ > Nhúng bản đồ > copy phần src="..."
        "maps_embed_url": os.getenv("MAPS_EMBED_URL", "https://www.google.com/maps?q=Qu%E1%BA%ADn+1+TP.HCM&output=embed"),
        "contact_email": os.getenv("CONTACT_EMAIL", "vobaoduyths@gmail.com"),
        "contact_phone": os.getenv("CONTACT_PHONE", "0334797252"),
        "facebook_url": os.getenv("FACEBOOK_URL", "https://www.facebook.com/profile.php?id=61596413622336"),
        "tiktok_url": os.getenv("TIKTOK_URL", "https://www.tiktok.com/@healthy.food8386"),
        "ai_mode": os.getenv("AI_MODE", "tools"),
    }
