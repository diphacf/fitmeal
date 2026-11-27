"""AI_MODE=claude (Issue #35). Không gọi Claude thật (tốn credit): kiểm tra kết nối MCP qua stdio và các lỗi cấu hình."""
import asyncio

import pytest

pytest.importorskip("duckdb")
pytest.importorskip("anthropic")

from data_platform.mcp_server import ai_client  # noqa: E402

TOOLS = {"describe_tables", "run_sql", "compare_plan_vs_actual", "get_fitmeal_financial_overview",
         "get_product_performance", "forecast_central_kitchen_prep", "get_subscription_metrics", "export_and_email_report"}


def test_mcp_server_lists_all_tools_over_stdio():
    assert set(asyncio.run(ai_client.list_tools())) == TOOLS


def test_every_admin_preset_has_a_question():
    assert set(ai_client.PRESET_PROMPTS) == {"financial_overview", "plan_vs_actual", "subscription_metrics",
                                             "kitchen_prep", "product_performance"}


def test_missing_api_key_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(ai_client, "load_dotenv", lambda: None)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    with pytest.raises(ai_client.HTTPException) as error:
        ai_client.ask_claude_and_report("Doanh thu tháng 10?", False, "")
    assert error.value.status_code == 503


def test_empty_question_is_rejected():
    with pytest.raises(ai_client.HTTPException) as error:
        ai_client.ask_claude_and_report("   ", False, "")
    assert error.value.status_code == 400


def test_admin_claude_mode_without_key(client, admin, monkeypatch):
    monkeypatch.setenv("AI_MODE", "claude")
    monkeypatch.setattr(ai_client, "load_dotenv", lambda: None)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    response = client.post("/api/admin/ai-analyze", headers=admin, json={"preset": "kitchen_prep"})
    assert response.status_code == 503 and "ANTHROPIC_API_KEY" in response.json()["detail"]
