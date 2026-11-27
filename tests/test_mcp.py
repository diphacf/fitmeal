"""Test MCP trên một file AI marts nhỏ tự tạo, không cần chạy cả pipeline."""
import json

import pytest

duckdb = pytest.importorskip("duckdb")
pytest.importorskip("mcp")

from data_platform.mcp_server import server  # noqa: E402


@pytest.fixture(autouse=True)
def ai_marts(tmp_path, monkeypatch):
    path = tmp_path / "ai.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("CREATE TABLE fct_plan_vs_actual (month INT, actual_revenue BIGINT, planned_revenue BIGINT)")
        con.execute("INSERT INTO fct_plan_vs_actual VALUES (1, 49990000, 50000000)")
        con.execute("CREATE TABLE fct_monthly_financials (month INT, total_revenue BIGINT, subscription_revenue BIGINT, "
                    "retail_revenue BIGINT, net_profit BIGINT, platform_fee BIGINT, shipping_fee BIGINT, "
                    "cumulative_cash_flow BIGINT)")
        con.execute("INSERT INTO fct_monthly_financials VALUES "
                    "(1, 100, 40, 60, -15, 5, 3, -115), (2, 200, 120, 80, 2, 5, 3, -113)")
        con.execute("CREATE TABLE fct_product_performance (meal_name VARCHAR, diet_type VARCHAR, meal_type VARCHAR, "
                    "category VARCHAR, quantity_sold BIGINT, revenue BIGINT, gross_profit BIGINT, gross_margin_pct DOUBLE, "
                    "avg_rating DOUBLE, review_count BIGINT)")
        con.execute("INSERT INTO fct_product_performance VALUES "
                    "('Ức gà', 'gym', 'retail', 'Gà', 10, 650000, 380000, 58.5, 4.5, 3), "
                    "('Đậu hũ', 'chay', 'retail', 'Chay', 4, 196000, 120000, 61.2, NULL, 0)")
        con.execute("CREATE TABLE fct_subscription_metrics (plan_type VARCHAR, active_subscriptions BIGINT, "
                    "paid_subscriptions BIGINT, renewed_subscriptions BIGINT)")
        con.execute("INSERT INTO fct_subscription_metrics VALUES ('chay', 1, 4, 1), ('gym', 2, 6, 3)")
        con.execute("CREATE TABLE fct_kitchen_demand (kind VARCHAR, diet_type VARCHAR, meal_id INT, "
                    "item_name VARCHAR, quantity INT)")
        con.execute("INSERT INTO fct_kitchen_demand VALUES ('suat_goi', 'chay', NULL, 'Gói Chay', 3), "
                    "('suat_goi', 'gym', NULL, 'Gói Gym', 6), ('sap_het', 'gym', 9, 'Cá hồi', 0)")
    secret = tmp_path / "secret.csv"
    secret.write_text("password\nabc\n", encoding="utf-8")
    monkeypatch.setenv("DUCKDB_AI_PATH", str(path))
    monkeypatch.setenv("ADMIN_EMAIL_ALLOWLIST", "admin@example.com")
    monkeypatch.setenv("REPORT_EXPORT_DIR", str(tmp_path / "reports"))
    monkeypatch.delenv("SMTP_USER", raising=False)
    monkeypatch.delenv("SMTP_APP_PASSWORD", raising=False)
    return secret


def test_compare_plan_vs_actual():
    assert json.loads(server.compare_plan_vs_actual())[0]["planned_revenue"] == 50000000


@pytest.mark.parametrize("query", [
    "DROP TABLE fct_plan_vs_actual", "INSERT INTO fct_plan_vs_actual VALUES (2, 1, 1)",
    "SELECT 1; DROP TABLE fct_plan_vs_actual", "COPY fct_plan_vs_actual TO 'x.csv'",
])
def test_run_sql_rejects_non_select(query):
    assert server.run_sql(query).startswith("Từ chối")


def test_run_sql_cannot_read_other_files(ai_marts):
    assert server.run_sql(f"SELECT * FROM read_csv('{ai_marts.as_posix()}')").startswith("Lỗi truy vấn")


def test_run_sql_unknown_table():
    assert server.run_sql("SELECT * FROM users").startswith("Lỗi truy vấn")


def test_email_outside_allowlist_is_refused():
    result = server.export_and_email_report("T", "S", "SELECT * FROM fct_plan_vs_actual", "hacker@evil.com")
    assert result.startswith("Từ chối")


def test_report_exports_csv_without_smtp():
    result = server.export_and_email_report("T", "S", "SELECT * FROM fct_plan_vs_actual", "admin@example.com")
    assert "thiếu cấu hình SMTP" in result


def test_missing_warehouse_message(monkeypatch):
    monkeypatch.setenv("DUCKDB_AI_PATH", "khong_ton_tai.duckdb")
    with pytest.raises(FileNotFoundError):
        server.compare_plan_vs_actual()


def test_subscription_metrics_overall_rate_uses_totals():
    data = json.loads(server.get_subscription_metrics())
    assert data["overall_renewal_rate_pct"] == 40.0  # (1 + 3) / (4 + 6), không phải trung bình 25% và 50%
    assert data["active_subscriptions"] == 3


def test_kitchen_prep():
    data = json.loads(server.forecast_central_kitchen_prep())
    assert data["total_daily_meals_to_cook"] == 9
    assert [w["item_name"] for w in data["low_stock_warnings"]] == ["Cá hồi"]


def test_financial_overview():
    data = json.loads(server.get_fitmeal_financial_overview())
    assert data["revenue_mix"]["subscription_pct"] == 53.33
    assert data["revenue_by_diet"][0]["diet_type"] == "gym"
    assert data["first_profitable_month"] == 2


def test_product_performance_limit_is_clamped():
    assert len(json.loads(server.get_product_performance(1))) == 1
    assert len(json.loads(server.get_product_performance(999))) == 2


def read_audit(tmp_path):
    with open(tmp_path / "reports" / "mcp_audit.jsonl", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def test_every_sql_and_email_is_audited(tmp_path):
    server.run_sql("SELECT * FROM fct_plan_vs_actual")
    server.run_sql("DROP TABLE fct_plan_vs_actual")
    server.export_and_email_report("T", "S", "SELECT 1", "hacker@evil.com")
    assert [row["action"] for row in read_audit(tmp_path)] == ["run_sql", "run_sql_refused", "email_refused"]


def test_report_email_is_sent_through_smtp(tmp_path, monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            pass

        def login(self, user, password):
            pass

        def send_message(self, message):
            sent.append(message)

    monkeypatch.setenv("SMTP_USER", "shop@example.com")
    monkeypatch.setenv("SMTP_APP_PASSWORD", "test-app-password")
    monkeypatch.setattr(server.smtplib, "SMTP", FakeSMTP)
    result = server.export_and_email_report("Tháng", "Tóm tắt", "SELECT * FROM fct_plan_vs_actual", "admin@example.com")
    assert result.startswith("Đã xuất") and sent[0]["To"] == "admin@example.com"
    assert read_audit(tmp_path)[-1]["action"] == "report_emailed"


def test_report_with_bad_sql_returns_error_instead_of_crashing():
    assert server.export_and_email_report("T", "S", "SELECT * FROM users", "admin@example.com").startswith("Lỗi truy vấn")
