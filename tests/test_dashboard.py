"""Test phần số liệu và email insight của dashboard Streamlit (không mở giao diện)."""
import pandas as pd
import pytest

pytest.importorskip("duckdb")
pytest.importorskip("mcp")

from data_platform.dashboard import insight_report  # noqa: E402
from data_platform.dashboard.data import overview, vnd, vnd_short  # noqa: E402
from data_platform.mcp_server import server  # noqa: E402


@pytest.fixture
def marts():
    fin = pd.DataFrame({
        "month": [1, 2, 3], "total_revenue": [50_000_000, 60_000_000, 80_000_000],
        "subscription_revenue": [20_000_000, 30_000_000, 44_000_000],
        "retail_revenue": [30_000_000, 30_000_000, 36_000_000], "variable_cost_cogs": [20_000_000] * 3,
        "shipping_fee": [1_000_000] * 3, "platform_fee": [1_000_000] * 3, "fixed_cost": [43_000_000] * 3,
        "net_profit": [-15_000_000, -5_000_000, 6_000_000],
        "cumulative_cash_flow": [-115_000_000, -120_000_000, -114_000_000]})
    plan = pd.DataFrame({"month": [1, 2, 3], "actual_revenue": fin.total_revenue,
                         "planned_revenue": [50_000_000, 65_000_000, 80_000_000],
                         "planned_net_profit": [-15_000_000, -5_000_000, 5_000_000]})
    products = pd.DataFrame({
        "meal_name": ["Ức gà", "Đậu hũ", "Gói Gym 7 ngày"], "diet_type": ["gym", "chay", "gym"],
        "meal_type": ["retail", "retail", "subscription"], "quantity_sold": [100, 40, 10],
        "revenue": [6_500_000, 1_960_000, 13_650_000], "gross_margin_pct": [57.5, 64.6, 57.9]})
    subs = pd.DataFrame({"plan_type": ["chay", "gym"], "renewal_rate_pct": [30.0, 45.0]})
    kitchen = pd.DataFrame({"kind": ["suat_goi", "sap_het"], "diet_type": ["gym", "gym"],
                            "item_name": ["Gói Gym", "Cá hồi"], "quantity": [9, 0]})
    return {"fct_monthly_financials": fin, "fct_plan_vs_actual": plan, "fct_product_performance": products,
            "fct_subscription_metrics": subs, "fct_kitchen_demand": kitchen}


def test_money_format_follows_vietnamese_style():
    assert vnd(65000) == "65.000 ₫"
    assert vnd_short(964_900_000) == "964,9 triệu ₫"
    assert vnd_short(-10_100_000) == "-10,1 triệu ₫"


def test_overview_sums_selected_months(marts):
    k = overview(marts["fct_monthly_financials"], marts["fct_plan_vs_actual"], (2, 3))
    assert k["revenue"] == 140_000_000 and k["planned_revenue"] == 145_000_000
    assert k["cash_flow_end"] == -114_000_000
    assert k["subscription_pct"] == 52.9


def test_insights_flag_target_renewal_and_stock(marts):
    insight = insight_report.build_insights(marts, (1, 3))
    text = " ".join([insight.headline, *insight.findings, *insight.actions])
    assert "190,0 triệu" in insight.headline and "chưa hòa vốn" in insight.headline
    assert "chưa tới mục tiêu 60%" in text          # tháng 3 gói chiếm 55%
    assert "gói Chay" in text and "Cá hồi" in text  # gia hạn thấp và món hết hàng đều có đề xuất
    assert "Có lãi từ tháng 3" in text


def test_insight_email_refuses_outside_allowlist(marts, tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL_ALLOWLIST", "admin@example.com")
    monkeypatch.setenv("REPORT_EXPORT_DIR", str(tmp_path))
    assert insight_report.send_insight_report(marts, (1, 3), "hacker@evil.com").startswith("Từ chối")
    assert not list(tmp_path.glob("*.csv"))


def test_insight_email_embeds_charts_and_csv(marts, tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    sent = []
    monkeypatch.setenv("ADMIN_EMAIL_ALLOWLIST", "admin@example.com")
    monkeypatch.setenv("REPORT_EXPORT_DIR", str(tmp_path))
    monkeypatch.setenv("SMTP_USER", "shop@example.com")
    monkeypatch.setenv("SMTP_APP_PASSWORD", "test-app-password")
    monkeypatch.setattr(server, "smtp_send", sent.append)
    result = insight_report.send_insight_report(marts, (1, 3), "Admin@Example.com", "Họp giao ban")
    assert result == "Đã gửi báo cáo insight tới admin@example.com."
    message = sent[0]
    images = [part for part in message.walk() if part.get_content_type() == "image/png"]
    assert len(images) == 4
    html = next(part for part in message.walk() if part.get_content_type() == "text/html").get_content()
    assert all(f"cid:{image['Content-ID'][1:-1]}" in html for image in images)
    assert "Họp giao ban" in html and "<script" not in html
    assert any(part.get_filename(" ").endswith(".csv") for part in message.walk())
