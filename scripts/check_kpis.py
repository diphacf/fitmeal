"""Đối chiếu số liệu tool MCP với đáp án mock_data/expected_kpis.json (Issue #37).

Chạy sau pipeline (backend.seed -> dlt -> dbt build -> build_ai_marts):
    python scripts/check_kpis.py
Chỉ đúng với mock data gốc: đặt hàng thử trên web làm doanh thu đổi thì sẽ lệch. Thoát mã 1 nếu có KPI lệch.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from data_platform.mcp_server import server  # noqa: E402


def compare() -> list[tuple[str, object, object]]:
    expected = json.loads((ROOT / "mock_data" / "expected_kpis.json").read_text(encoding="utf-8"))
    overview = json.loads(server.get_fitmeal_financial_overview())
    subs = json.loads(server.get_subscription_metrics())
    kitchen = json.loads(server.forecast_central_kitchen_prep())
    plan = json.loads(server.compare_plan_vs_actual())
    return [
        ("Tổng doanh thu 10 tháng", expected["total_revenue"], overview["revenue_mix"]["total_revenue"]),
        ("Tổng lợi nhuận ròng", expected["total_net_profit"], overview["revenue_mix"]["total_net_profit"]),
        ("Tỷ trọng Subscription (%)", expected["subscription_pct"], overview["revenue_mix"]["subscription_pct"]),
        ("Doanh thu theo chế độ ăn", expected["revenue_by_diet"],
         {r["diet_type"]: r["revenue"] for r in overview["revenue_by_diet"]}),
        ("Phí nền tảng", expected["platform_fee_total"], overview["revenue_mix"]["platform_fee"]),
        ("Phí giao hàng", expected["shipping_fee_total"], overview["revenue_mix"]["shipping_fee"]),
        ("Gói đang chạy", expected["active_subscriptions"], {r["plan_type"]: r["active_subscriptions"] for r in subs["by_plan"]}),
        ("Tỷ lệ gia hạn (%)", expected["renewal_rate_pct"], subs["overall_renewal_rate_pct"]),
        ("Suất cần nấu mỗi ngày", expected["daily_meals_to_cook"], kitchen["total_daily_meals_to_cook"]),
        ("Món sắp hết (id)", expected["low_stock_meal_ids"], sorted(w["meal_id"] for w in kitchen["low_stock_warnings"])),
        ("Doanh thu từng tháng", {int(m): v["total_revenue"] for m, v in expected["monthly"].items()},
         {row["month"]: row["actual_revenue"] for row in plan}),
    ]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rows = compare()
    for name, want, got in rows:
        print(f"{'OK  ' if want == got else 'LỆCH'} {name}: đáp án {want} | thực tế {got}")
    failed = [name for name, want, got in rows if want != got]
    print("Tất cả KPI khớp." if not failed else f"{len(failed)} KPI lệch: {', '.join(failed)}")
    sys.exit(1 if failed else 0)
