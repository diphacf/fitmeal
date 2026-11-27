"""Đọc AI marts (fct_*) và tính số cho dashboard. Không import Streamlit để test được bằng pytest.
Chỉ đọc bảng đã tổng hợp, không có dữ liệu cá nhân (giống MCP server)."""
import json
import os

import pandas as pd

from data_platform.mcp_server import server

DIET_LABELS = {"chay": "Chay", "man": "Mặn cân bằng", "gym": "Gym"}
SUBSCRIPTION_TARGET_PCT = 60  # mục tiêu tỷ trọng 60% Subscription / 40% Retail

# Báo cáo gửi được qua email: tên hiển thị, câu SELECT đính kèm (giống /api/admin/ai-analyze)
REPORTS = {
    "plan_vs_actual": ("Kế hoạch so với thực tế (Bảng 7.3)", "SELECT * FROM fct_plan_vs_actual ORDER BY month"),
    "financial_overview": ("Tổng quan tài chính theo tháng", "SELECT * FROM fct_monthly_financials ORDER BY month"),
    "product_performance": ("Hiệu quả từng món và gói", "SELECT * FROM fct_product_performance ORDER BY revenue DESC"),
    "subscription_metrics": ("Gói định kỳ: gia hạn và CLV", "SELECT * FROM fct_subscription_metrics"),
    "kitchen_prep": ("Bếp trung tâm: số suất cần nấu", "SELECT * FROM fct_kitchen_demand"),
}


def vnd(amount: float) -> str:
    """65000 -> '65.000 ₫' (dấu chấm ngăn nghìn theo cách viết tiền Việt Nam)."""
    return f"{round(amount):,}".replace(",", ".") + " ₫"


def vnd_short(amount: float) -> str:
    """Số lớn cho thẻ KPI: 649.900.000 -> '649,9 triệu ₫'."""
    sign = "-" if amount < 0 else ""
    value = abs(amount)
    if value >= 1e9:
        text = f"{value / 1e9:.2f} tỷ"
    elif value >= 1e6:
        text = f"{value / 1e6:.1f} triệu"
    else:
        return vnd(amount)
    return sign + text.replace(".", ",") + " ₫"


def load_marts() -> dict[str, pd.DataFrame]:
    tables = ["fct_monthly_financials", "fct_plan_vs_actual", "fct_product_performance",
              "fct_subscription_metrics", "fct_kitchen_demand"]
    with server.get_conn() as con:
        return {name: con.execute(f"SELECT * FROM {name}").df() for name in tables}  # tên bảng cố định, không lấy từ người dùng


def overview(fin: pd.DataFrame, plan: pd.DataFrame, months: tuple[int, int]) -> dict:
    """KPI trong khoảng tháng: doanh thu, lợi nhuận, dòng tiền lũy kế cuối kỳ, tỷ trọng gói."""
    lo, hi = months
    f = fin[(fin.month >= lo) & (fin.month <= hi)]
    p = plan[(plan.month >= lo) & (plan.month <= hi)]
    revenue = float(f.total_revenue.sum())
    return {
        "revenue": revenue,
        "planned_revenue": float(p.planned_revenue.sum()),
        "net_profit": float(f.net_profit.sum()),
        "planned_net_profit": float(p.planned_net_profit.sum()),
        "cash_flow_end": float(f.sort_values("month").cumulative_cash_flow.iloc[-1]) if len(f) else 0.0,
        "subscription_pct": round(100 * float(f.subscription_revenue.sum()) / revenue, 1) if revenue else 0.0,
    }


def email_history(limit: int = 50) -> pd.DataFrame:
    """Lịch sử xuất/gửi báo cáo lấy từ file audit của MCP server, mới nhất trước."""
    path = os.path.join(os.getenv("REPORT_EXPORT_DIR", "./reports_exported"), "mcp_audit.jsonl")
    if not os.path.exists(path):
        return pd.DataFrame(columns=["at", "action", "recipient", "title"])
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    rows = [r for r in rows if r.get("action") in ("report_emailed", "email_refused", "email_error", "report_exported")]
    frame = pd.DataFrame(rows, columns=["at", "action", "recipient", "title", "error"])
    return frame.sort_values("at", ascending=False).head(limit)


def allowlist() -> list[str]:
    return [e.strip() for e in os.getenv("ADMIN_EMAIL_ALLOWLIST", "").split(",") if e.strip()]


smtp_ready = server.smtp_ready
