"""Chuỗi dlt -> dbt -> AI marts (mỗi tối) và báo cáo tuần gửi Admin.
Mở giao diện: dagster dev -m data_platform.dagster_app.definitions  (rồi bật 2 schedule trong tab Automation)"""
import shutil
import subprocess
import sys
from pathlib import Path

from dagster import (
    AssetExecutionContext,
    AssetKey,
    AssetSelection,
    AssetSpec,
    Definitions,
    MaterializeResult,
    ScheduleDefinition,
    asset,
    define_asset_job,
    multi_asset,
)
from dagster_dbt import DbtCliResource, DbtProject, dbt_assets

from data_platform.dlt_pipeline import TABLES

ROOT = Path(__file__).resolve().parents[2]
DBT_DIR = ROOT / "data_platform" / "dbt_project"
DBT_EXE = shutil.which("dbt", path=str(Path(sys.executable).parent)) or "dbt"  # dbt trong venv, không phụ thuộc PATH

dbt_project = DbtProject(project_dir=DBT_DIR, profiles_dir=DBT_DIR)
dbt_project.prepare_if_dev()  # dagster dev tự chạy dbt parse
if not dbt_project.manifest_path.exists():  # chạy ngoài dagster dev (pytest, script) thì tự parse một lần
    subprocess.run([DBT_EXE, "parse", "--profiles-dir", "."], cwd=DBT_DIR, check=True)


# Tên asset ["raw", <bảng>] trùng với source('raw', <bảng>) trong dbt, nên Dagster tự nối dlt -> stg_*
@multi_asset(specs=[AssetSpec(AssetKey(["raw", table])) for table in TABLES])
def raw_tables():
    """Kéo dữ liệu từ DB vận hành sang DuckDB schema raw (dlt)."""
    subprocess.run([sys.executable, "data_platform/dlt_pipeline.py"], cwd=ROOT, check=True)


@dbt_assets(manifest=dbt_project.manifest_path, project=dbt_project)
def fitmeal_dbt(context: AssetExecutionContext, dbt: DbtCliResource):
    """Mỗi seed, model stg_*, fct_* là một asset; dbt build chạy luôn dbt test."""
    yield from dbt.cli(["build"], context=context).stream()


@asset(deps=[fitmeal_dbt])
def ai_marts() -> None:
    """Tạo file chỉ chứa bảng fct_* cho MCP Server (không dữ liệu cá nhân)."""
    subprocess.run([sys.executable, "data_platform/mcp_server/build_ai_marts.py"], cwd=ROOT, check=True)


@asset(deps=[ai_marts])
def weekly_report(context: AssetExecutionContext) -> MaterializeResult:
    """Xuất báo cáo so sánh Bảng 7.3 và gửi tới ADMIN_EMAIL_RECIPIENT (thiếu SMTP thì chỉ xuất file)."""
    from data_platform.mcp_server import server

    status = server.export_and_email_report(
        report_title="Báo cáo tuần: thực tế so với Bảng 7.3",
        summary_markdown="Báo cáo tự động từ Dagster. Cột *_diff = thực tế − kế hoạch (đồng). Dữ liệu mô phỏng.",
        sql_for_attachment="SELECT * FROM fct_plan_vs_actual ORDER BY month",
    )
    context.log.info(status)
    return MaterializeResult(metadata={"status": status})


refresh_job = define_asset_job("refresh_warehouse", AssetSelection.all() - AssetSelection.assets(weekly_report))
report_job = define_asset_job("weekly_report_job", AssetSelection.assets(weekly_report))

defs = Definitions(
    assets=[raw_tables, fitmeal_dbt, ai_marts, weekly_report],
    jobs=[refresh_job, report_job],
    schedules=[
        ScheduleDefinition(job=refresh_job, cron_schedule="0 22 * * *", execution_timezone="Asia/Ho_Chi_Minh"),
        ScheduleDefinition(job=report_job, cron_schedule="0 8 * * 1", execution_timezone="Asia/Ho_Chi_Minh"),
    ],
    resources={"dbt": DbtCliResource(project_dir=dbt_project, profiles_dir=str(DBT_DIR), dbt_executable=DBT_EXE)},
)
