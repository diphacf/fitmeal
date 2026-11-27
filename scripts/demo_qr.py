"""Tạo demo_qr.png từ link demo (Cloudflare Tunnel hoặc Render) để chiếu lên slide.

Chạy: python scripts/demo_qr.py https://ten-ngau-nhien.trycloudflare.com
Link Tunnel đổi mỗi lần chạy lại cloudflared, nên tạo lại QR trước buổi demo.
"""
import argparse
import sys
from urllib.parse import urlparse

import qrcode


def make_qr(url: str, output: str = "demo_qr.png") -> str:
    if urlparse(url).scheme not in ("http", "https"):
        raise SystemExit("Link phải bắt đầu bằng http:// hoặc https://")
    qrcode.make(url).save(output)
    return output


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # terminal Windows mặc định không in được tiếng Việt
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Tạo mã QR cho link demo FITMEAL")
    parser.add_argument("url")
    parser.add_argument("--output", default="demo_qr.png")
    args = parser.parse_args()
    print("Đã tạo", make_qr(args.url, args.output))
