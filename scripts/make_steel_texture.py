"""Sinh ảnh nền thép xước (brushed stainless) cho theme "khay inox chia ngăn".

Ảnh được tạo hoàn toàn bằng code (nhiễu ngẫu nhiên kéo dài theo chiều ngang), không lấy từ nguồn ngoài.
Chạy lại để tạo lại:  python scripts/make_steel_texture.py
Ra 3 file trong web_frontend/static/img/: steel-page.jpg (nền trang, vân rất nhẹ, trung bình #e9ecef),
steel.jpg (mặt khay, sáng hơn nền để khay nổi lên) và steel-well.jpg (lòng ngăn, tối hơn).
Ảnh lặp liền mạch theo cả hai chiều vì nhiễu được làm mờ theo kiểu vòng (wrap).
"""
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parents[1] / "web_frontend" / "static" / "img"
SIZE = 512


def brushed(base: float, contrast: float, seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, 1, (SIZE, SIZE))
    # vệt xước ngang: làm mờ mạnh theo trục x (cuộn vòng để ảnh lặp liền mạch), nhẹ theo trục y
    streak = sum(np.roll(noise, k, axis=1) for k in range(-40, 41)) / 81
    streak = (streak + np.roll(streak, 1, axis=0) + np.roll(streak, -1, axis=0)) / 3
    fine = rng.normal(0, 1, (SIZE, SIZE)) * 0.25  # hạt mịn của kim loại
    value = base + contrast * (streak / streak.std()) + contrast * 0.35 * fine
    value = np.clip(value, 0, 255)
    rgb = np.stack([value * 0.985, value * 0.995, value * 1.012], axis=-1)  # thép hơi ánh lạnh
    return Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"), "RGB")


if __name__ == "__main__":
    brushed(234, 3.5, 5).save(OUT / "steel-page.jpg", quality=82, optimize=True)
    brushed(241, 6, 7).save(OUT / "steel.jpg", quality=82, optimize=True)
    brushed(206, 8, 11).save(OUT / "steel-well.jpg", quality=82, optimize=True)
    print("Đã tạo steel-page.jpg, steel.jpg và steel-well.jpg trong", OUT)
