"""Trợ lý AI chế độ tools trên bản Render: đọc deploy/fitmeal_ai_marts.duckdb, không gửi email."""
import sys
from pathlib import Path

MARTS = Path(__file__).resolve().parent.parent / "deploy" / "fitmeal_ai_marts.duckdb"


def test_render_marts_answer_preset(client, admin, monkeypatch):
    monkeypatch.setenv("AI_MODE", "tools")
    monkeypatch.setenv("DUCKDB_AI_PATH", str(MARTS))
    response = client.post("/api/admin/ai-analyze", headers=admin, json={"preset": "subscription_metrics"})
    assert response.status_code == 200 and "renewal_rate_pct" in response.json()["result"]


def test_render_email_without_pandas_returns_message(client, admin, monkeypatch):
    monkeypatch.setenv("AI_MODE", "tools")
    monkeypatch.setenv("DUCKDB_AI_PATH", str(MARTS))
    monkeypatch.setitem(sys.modules, "data_platform.dashboard.data", None)  # giả lập Render không có pandas
    response = client.post("/api/admin/ai-analyze", headers=admin,
                           json={"preset": "plan_vs_actual", "send_email": True, "admin_email": "a@b.vn"})
    assert response.status_code == 200 and "Render" in response.json()["email_sent_status"]


def test_missing_marts_returns_503(client, admin, monkeypatch):
    monkeypatch.setenv("AI_MODE", "tools")
    monkeypatch.setenv("DUCKDB_AI_PATH", str(MARTS.with_name("khong_co.duckdb")))
    assert client.post("/api/admin/ai-analyze", headers=admin, json={"preset": "plan_vs_actual"}).status_code == 503
