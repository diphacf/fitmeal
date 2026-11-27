"""FITMEAL MCP Server. Chỉ đọc file AI marts (bảng fct_*, không dữ liệu cá nhân).
Chạy như MCP server: python -m data_platform.mcp_server.server
Hàm gắn @mcp.tool() vẫn gọi được như hàm Python, nên /api/admin/ai-analyze dùng thẳng ở chế độ AI_MODE=tools."""
import json
import os
import re
import smtplib
from datetime import datetime
from email.message import EmailMessage
from html import escape

import duckdb
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

mcp = FastMCP("fitmeal-admin-analytics")
MAX_ROWS = 200


def audit(action: str, **detail) -> None:
    """Ghi mỗi câu SQL và mỗi lần xuất/gửi báo cáo vào file JSON lines (rủi ro R4), để Admin xem AI đã đọc gì."""
    export_dir = os.getenv("REPORT_EXPORT_DIR", "./reports_exported")
    os.makedirs(export_dir, exist_ok=True)
    line = {"at": datetime.now().isoformat(timespec="seconds"), "action": action, **detail}
    with open(os.path.join(export_dir, "mcp_audit.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")


def as_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def get_conn() -> duckdb.DuckDBPyConnection:
    path = os.getenv("DUCKDB_AI_PATH", "./data/fitmeal_ai_marts.duckdb")
    if not os.path.exists(path):
        raise FileNotFoundError("Chưa có kho dữ liệu AI. Chạy pipeline dlt, dbt rồi build_ai_marts (xem README).")
    # enable_external_access=false chặn read_csv/ATTACH đọc file khác trên máy chủ
    return duckdb.connect(path, read_only=True, config={"enable_external_access": "false"})


def query_rows(sql: str) -> list[dict]:
    with get_conn() as con:
        cursor = con.execute(sql)
        columns = [c[0] for c in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchmany(MAX_ROWS)]


def is_safe_select(query: str) -> bool:
    text = query.strip().rstrip(";")
    return re.match(r"(?is)^(select|with)\b", text) is not None and ";" not in text


@mcp.tool()
def describe_tables() -> str:
    """Liệt kê các bảng và cột trong kho dữ liệu AI của FITMEAL."""
    return as_json(query_rows("SELECT table_name, column_name, data_type FROM information_schema.columns "
                              "ORDER BY table_name, ordinal_position"))


@mcp.tool()
def run_sql(query: str) -> str:
    """Chạy một câu SELECT trên kho dữ liệu AI (chỉ đọc), tối đa 200 dòng."""
    if not is_safe_select(query):
        audit("run_sql_refused", query=query)
        return "Từ chối: chỉ cho phép một câu SELECT."
    try:
        rows = query_rows(query)
    except duckdb.Error as error:
        audit("run_sql_error", query=query, error=str(error))
        return f"Lỗi truy vấn: {error}"
    audit("run_sql", query=query, rows=len(rows))
    return as_json(rows)


@mcp.tool()
def compare_plan_vs_actual() -> str:
    """So sánh thực tế từng tháng với kế hoạch Bảng 7.3: doanh thu, chi phí, lợi nhuận, dòng tiền và chênh lệch."""
    return as_json(query_rows("SELECT * FROM fct_plan_vs_actual ORDER BY month"))


@mcp.tool()
def get_fitmeal_financial_overview() -> str:
    """Tổng quan 10 tháng: tỷ trọng doanh thu Subscription/Retail so với mục tiêu 60/40, doanh thu theo chế độ ăn,
    phí nền tảng, phí giao, lợi nhuận và mốc hoàn vốn 100 triệu. Tiền tính bằng đồng."""
    totals = query_rows(
        "SELECT SUM(total_revenue) AS total_revenue, "
        "ROUND(100.0 * SUM(subscription_revenue) / SUM(total_revenue), 2) AS subscription_pct, "
        "ROUND(100.0 * SUM(retail_revenue) / SUM(total_revenue), 2) AS retail_pct, "
        "SUM(net_profit) AS total_net_profit, SUM(platform_fee) AS platform_fee, SUM(shipping_fee) AS shipping_fee "
        "FROM fct_monthly_financials")[0]
    by_diet = query_rows("SELECT diet_type, SUM(revenue) AS revenue, SUM(gross_profit) AS gross_profit, "
                         "ROUND(100.0 * SUM(gross_profit) / NULLIF(SUM(revenue), 0), 1) AS gross_margin_pct "
                         "FROM fct_product_performance GROUP BY diet_type ORDER BY revenue DESC")
    profitable = query_rows("SELECT MIN(month) AS month FROM fct_monthly_financials WHERE net_profit > 0")[0]
    return as_json({
        "revenue_mix": totals,
        "revenue_by_diet": by_diet,
        "first_profitable_month": profitable["month"],
        # Mock bám kế hoạch nên dòng tiền tháng 10 xấp xỉ 0 (lệch vài trăm nghìn đồng): coi như hoàn vốn tháng 10
        "month_10_cumulative_cash_flow": query_rows(
            "SELECT cumulative_cash_flow FROM fct_monthly_financials ORDER BY month DESC LIMIT 1")[0]["cumulative_cash_flow"],
        "business_targets": {
            "initial_investment_vnd": 100_000_000, "operating_breakeven_month": 3, "payback_month": 10,
            "month_10_target_revenue_vnd": 130_000_000, "target_subscription_pct": 60.0, "target_retail_pct": 40.0,
        },
    })


@mcp.tool()
def get_product_performance(top: int = 10) -> str:
    """Món và gói bán chạy nhất theo doanh thu: số phần, doanh thu, biên lãi gộp (%), điểm đánh giá."""
    top = max(1, min(int(top), 50))
    return as_json(query_rows("SELECT meal_name, diet_type, meal_type, category, quantity_sold, revenue, "
                              "gross_margin_pct, avg_rating, review_count FROM fct_product_performance "
                              f"ORDER BY revenue DESC LIMIT {top}"))


@mcp.tool()
def forecast_central_kitchen_prep() -> str:
    """Số suất Bếp trung tâm cần nấu mỗi ngày cho gói đang chạy (gói × 3 bữa) và món lẻ sắp hết (tồn dưới 10)."""
    rows = query_rows("SELECT kind, diet_type, meal_id, item_name, quantity FROM fct_kitchen_demand")
    prep = [r for r in rows if r["kind"] == "suat_goi"]
    return as_json({
        "active_subscription_demand": prep,
        "total_daily_meals_to_cook": sum(r["quantity"] for r in prep),
        "low_stock_warnings": [r for r in rows if r["kind"] == "sap_het"],
    })


@mcp.tool()
def get_subscription_metrics() -> str:
    """Theo từng gói Chay/Mặn/Gym: gói đang chạy, tỷ lệ gia hạn (%), doanh thu trung bình mỗi khách và CLV ước tính (đồng)."""
    rows = query_rows("SELECT * FROM fct_subscription_metrics ORDER BY plan_type")
    paid = sum(r["paid_subscriptions"] for r in rows)
    renewed = sum(r["renewed_subscriptions"] for r in rows)
    return as_json({
        "by_plan": rows,
        # Tỷ lệ chung tính lại từ tổng, không lấy trung bình 3 tỷ lệ
        "overall_renewal_rate_pct": round(100 * renewed / paid, 1) if paid else None,
        "active_subscriptions": sum(r["active_subscriptions"] for r in rows),
        "clv_assumption": "CLV = doanh thu trung bình mỗi khách / (1 - tỷ lệ gia hạn); giả định của nhóm",
    })


def allowed_recipient(recipient_email: str = "") -> str | None:
    """Trả về email nhận (chữ thường) nếu nằm trong ADMIN_EMAIL_ALLOWLIST, ngược lại None."""
    allowed = {e.strip().lower() for e in os.getenv("ADMIN_EMAIL_ALLOWLIST", "").split(",") if e.strip()}
    target = (recipient_email or os.getenv("ADMIN_EMAIL_RECIPIENT", "")).strip().lower()
    return target if target in allowed else None


def smtp_send(message: EmailMessage) -> None:
    """Gửi qua Gmail SMTP bằng App Password trong .env. Lỗi mạng/SMTP để người gọi tự bắt."""
    with smtplib.SMTP(os.getenv("SMTP_HOST", "smtp.gmail.com"), int(os.getenv("SMTP_PORT", "587")), timeout=30) as smtp:
        smtp.starttls()
        smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_APP_PASSWORD"])
        smtp.send_message(message)


def smtp_ready() -> bool:
    return bool(os.getenv("SMTP_USER") and os.getenv("SMTP_APP_PASSWORD"))


@mcp.tool()
def export_and_email_report(report_title: str, summary_markdown: str, sql_for_attachment: str, recipient_email: str = "") -> str:
    """Xuất kết quả truy vấn ra CSV + HTML rồi gửi tới Admin. Chỉ gửi tới địa chỉ trong ADMIN_EMAIL_ALLOWLIST."""
    target = allowed_recipient(recipient_email)
    if target is None:
        target = (recipient_email or os.getenv("ADMIN_EMAIL_RECIPIENT", "")).strip().lower()
        audit("email_refused", recipient=target, title=report_title)
        return "Từ chối: email nhận không nằm trong danh sách Admin."
    if not is_safe_select(sql_for_attachment):
        audit("email_refused", recipient=target, title=report_title, query=sql_for_attachment)
        return "Từ chối: chỉ cho phép một câu SELECT."

    export_dir = os.getenv("REPORT_EXPORT_DIR", "./reports_exported")
    os.makedirs(export_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = os.path.join(export_dir, f"fitmeal_report_{stamp}.csv")
    try:
        with get_conn() as con:
            frame = con.execute(sql_for_attachment).df()
    except duckdb.Error as error:
        audit("export_error", query=sql_for_attachment, error=str(error))
        return f"Lỗi truy vấn: {error}"
    frame.to_csv(csv_path, index=False, encoding="utf-8-sig")
    html_path = csv_path.replace(".csv", ".html")
    html = (f"<h2>{escape(report_title)}</h2><p style='white-space:pre-line'>{escape(summary_markdown)}</p>"
            f"{frame.to_html(index=False, border=1)}<p>Dữ liệu mô phỏng. Email gửi tự động từ FITMEAL MCP Server.</p>")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)

    smtp_user, smtp_password = os.getenv("SMTP_USER"), os.getenv("SMTP_APP_PASSWORD")
    if not (smtp_user and smtp_password):
        audit("report_exported", recipient=target, title=report_title, file=csv_path, query=sql_for_attachment)
        return f"Đã xuất {csv_path} và {html_path}; chưa gửi Email vì thiếu cấu hình SMTP trong .env."
    message = EmailMessage()
    message["Subject"] = f"[FITMEAL ADMIN REPORT] {report_title} ({datetime.now():%d/%m/%Y})"
    message["From"] = smtp_user
    message["To"] = target
    message.set_content(summary_markdown)
    message.add_alternative(html, subtype="html")
    with open(csv_path, "rb") as f:
        message.add_attachment(f.read(), maintype="text", subtype="csv", filename=os.path.basename(csv_path))
    try:
        smtp_send(message)
    except (smtplib.SMTPException, OSError) as error:
        audit("email_error", recipient=target, title=report_title, file=csv_path, error=str(error))
        return f"Đã xuất {csv_path} nhưng gửi Email lỗi: {error}"
    audit("report_emailed", recipient=target, title=report_title, file=csv_path, query=sql_for_attachment)
    return f"Đã xuất {csv_path} và gửi Email tới {target}."


if __name__ == "__main__":
    mcp.run()
