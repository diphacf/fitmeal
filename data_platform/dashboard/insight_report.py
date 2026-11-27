# ruff: noqa: E501  (mẫu HTML email viết inline CSS trên một dòng cho dễ đọc)
"""Báo cáo insight theo mẫu của Data Analyst: tóm tắt, điểm chính, biểu đồ, đề xuất, ghi chú dữ liệu.
Nhận xét sinh bằng quy tắc từ bảng fct_* (không gọi AI), nên số trong thư luôn khớp số trong kho dữ liệu.
Biểu đồ vẽ bằng matplotlib thành PNG, nhúng thẳng vào thư (cid) để Gmail hiện ngay, không cần tải ảnh ngoài."""
import base64
import io
import os
import smtplib
from dataclasses import dataclass, field
from datetime import datetime
from email.message import EmailMessage
from email.utils import make_msgid
from html import escape

import pandas as pd

from data_platform.dashboard.data import DIET_LABELS, SUBSCRIPTION_TARGET_PCT, overview, vnd, vnd_short
from data_platform.mcp_server import server

INK, LEAF, ACT, CHILI, MUTED, LINE = "#20262d", "#2f7d4f", "#e8a317", "#c8372d", "#545c66", "#c3cad2"


@dataclass
class Insight:
    title: str
    headline: str
    findings: list[str] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)


def pct(value: float) -> str:
    return f"{value:.1f}%".replace(".", ",")


def build_insights(marts: dict[str, pd.DataFrame], months: tuple[int, int]) -> Insight:
    lo, hi = months
    fin = marts["fct_monthly_financials"].sort_values("month")
    plan = marts["fct_plan_vs_actual"]
    products, subs = marts["fct_product_performance"], marts["fct_subscription_metrics"]
    kitchen = marts["fct_kitchen_demand"]
    f = fin[(fin.month >= lo) & (fin.month <= hi)]
    k = overview(fin, plan, months)
    last = f.iloc[-1]
    prev = fin[fin.month == hi - 1]
    reach = 100 * k["revenue"] / k["planned_revenue"] if k["planned_revenue"] else 0
    last_share = 100 * last.subscription_revenue / last.total_revenue if last.total_revenue else 0
    first_share = 100 * f.iloc[0].subscription_revenue / f.iloc[0].total_revenue if f.iloc[0].total_revenue else 0
    cash = float(last.cumulative_cash_flow)

    title = f"Tình hình kinh doanh tháng {lo}–{hi}" if lo != hi else f"Tình hình kinh doanh tháng {hi}"
    headline = (f"Doanh thu tháng {lo}–{hi} đạt {vnd_short(k['revenue'])}, bằng {pct(reach)} kế hoạch. "
                + (f"Lợi nhuận ròng cộng dồn {vnd_short(k['net_profit'])}" if k["net_profit"] >= 0
                   else f"Lỗ ròng cộng dồn {vnd_short(-k['net_profit'])}") + "; dòng tiền lũy kế cuối kỳ "
                + ("đã dương, FITMEAL đã hòa vốn." if cash >= 0 else
                   f"còn âm {vnd_short(-cash)}, gần như hòa vốn." if last.net_profit > -cash else
                   f"còn âm {vnd_short(-cash)}, chưa hòa vốn."))

    findings = []
    if len(prev):
        growth = 100 * (last.total_revenue - prev.iloc[0].total_revenue) / prev.iloc[0].total_revenue
        findings.append(f"Doanh thu tháng {hi} là {vnd_short(last.total_revenue)}, "
                        f"{'tăng' if growth >= 0 else 'giảm'} {pct(abs(growth))} so với tháng {hi - 1}.")
    findings.append(f"Gói định kỳ chiếm {pct(last_share)} doanh thu tháng {hi} (tháng {lo}: {pct(first_share)}), "
                    + ("đã vượt" if last_share >= SUBSCRIPTION_TARGET_PCT else "chưa tới")
                    + f" mục tiêu {SUBSCRIPTION_TARGET_PCT}%.")
    profitable = f[f.net_profit > 0]
    if len(profitable):
        margin = 100 * last.net_profit / last.total_revenue
        findings.append(f"Có lãi từ tháng {int(profitable.iloc[0].month)}; biên lợi nhuận ròng tháng {hi} là {pct(margin)}.")
    else:
        findings.append(f"Chưa có tháng nào có lãi trong kỳ; tháng {hi} lỗ {vnd_short(-last.net_profit)}.")
    if cash < 0 and last.net_profit > 0:
        months_left = -cash / last.net_profit
        if months_left <= 1:
            findings.append(f"Lãi một tháng ({vnd_short(last.net_profit)}) đã lớn hơn phần dòng tiền còn âm, "
                            f"nên tháng {hi + 1} sẽ hòa vốn nếu giữ mức lãi này.")
        elif months_left < 10:
            findings.append(f"Giữ mức lãi tháng {hi}, cần thêm khoảng {f'{months_left:.1f}'.replace('.', ',')} tháng "
                            "để dòng tiền lũy kế về 0.")
        else:
            findings.append("Với mức lãi hiện tại, hòa vốn còn hơn 10 tháng nữa.")
    retail = products[products.meal_type == "retail"].sort_values("revenue", ascending=False)
    plans = products[products.meal_type == "subscription"].sort_values("revenue", ascending=False)
    if len(retail):
        top, low = retail.iloc[0], retail.sort_values("gross_margin_pct").iloc[0]
        tail = (f"đây cũng là món có biên lãi gộp thấp nhất ({pct(low.gross_margin_pct)})." if low.meal_name == top.meal_name
                else f"biên lãi gộp thấp nhất là {low.meal_name} ({pct(low.gross_margin_pct)}).")
        findings.append(f"Cả kỳ dữ liệu, món lẻ bán tốt nhất: {top.meal_name} ({int(top.quantity_sold)} suất, "
                        f"{vnd_short(top.revenue)}); {tail}")
    if len(plans):
        findings.append(f"Gói mang về nhiều tiền nhất: {plans.iloc[0].meal_name} ({vnd_short(plans.iloc[0].revenue)}).")
    if len(subs):
        best, worst = subs.sort_values("renewal_rate_pct").iloc[-1], subs.sort_values("renewal_rate_pct").iloc[0]
        findings.append(f"Tỷ lệ gia hạn cao nhất ở gói {DIET_LABELS.get(best.plan_type, best.plan_type)} "
                        f"({pct(best.renewal_rate_pct)}), thấp nhất ở gói {DIET_LABELS.get(worst.plan_type, worst.plan_type)} "
                        f"({pct(worst.renewal_rate_pct)}).")

    actions = []
    if last_share < SUBSCRIPTION_TARGET_PCT:
        actions.append(f"Đẩy bán gói 7 ngày cho khách mua lẻ nhiều lần để kéo tỷ trọng gói lên {SUBSCRIPTION_TARGET_PCT}%.")
    if len(subs) and worst.renewal_rate_pct < 40:
        actions.append(f"Xem lại thực đơn và ưu đãi gia hạn của gói {DIET_LABELS.get(worst.plan_type, worst.plan_type)}: "
                       f"chưa tới 4/10 khách gia hạn.")
    out = kitchen[(kitchen.kind == "sap_het") & (kitchen.quantity == 0)]
    low_stock = kitchen[(kitchen.kind == "sap_het") & (kitchen.quantity > 0)]
    if len(out):
        actions.append("Nhập thêm nguyên liệu cho món đã hết hàng: " + ", ".join(out.item_name) + ".")
    if len(low_stock):
        actions.append("Theo dõi tồn kho các món sắp hết: " + ", ".join(low_stock.item_name) + ".")
    if cash < 0:
        actions.append("Giữ chi phí cố định ở mức hiện tại cho tới khi dòng tiền lũy kế dương.")
    if len(retail) and retail.sort_values("gross_margin_pct").iloc[0].gross_margin_pct < 58:
        actions.append(f"Rà lại giá vốn món {retail.sort_values('gross_margin_pct').iloc[0].meal_name}.")
    return Insight(title, headline, findings, actions or ["Chưa có điểm nào cần xử lý gấp trong kỳ này."])


def render_charts(marts: dict[str, pd.DataFrame], months: tuple[int, int]) -> dict[str, bytes]:
    """Trả về {tên: PNG}. Import matplotlib trong hàm để test phần chữ không cần cài matplotlib."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": ["Segoe UI", "Arial", "DejaVu Sans"], "font.size": 10,
                         "axes.edgecolor": LINE, "axes.labelcolor": MUTED, "xtick.color": MUTED,
                         "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": True, "grid.color": "#e3e7eb", "axes.axisbelow": True})
    lo, hi = months
    fin = marts["fct_monthly_financials"].sort_values("month")
    f = fin[(fin.month >= lo) & (fin.month <= hi)]
    p = marts["fct_plan_vs_actual"].sort_values("month")
    p = p[(p.month >= lo) & (p.month <= hi)]
    charts = {}

    def save(fig, name):
        buffer = io.BytesIO()
        fig.savefig(buffer, format="png", dpi=160, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        charts[name] = buffer.getvalue()

    fig, ax = plt.subplots(figsize=(6.4, 2.8))
    ax.bar(p.month, p.actual_revenue / 1e6, color=INK, width=0.6, label="Thực tế")
    ax.scatter(p.month, p.planned_revenue / 1e6, marker="_", s=420, linewidths=3, color=ACT, label="Kế hoạch", zorder=3)
    ax.set_xticks(p.month, [f"T{m}" for m in p.month])
    ax.set_ylabel("Triệu ₫")
    ax.legend(frameon=False, loc="upper left", ncols=2)
    save(fig, "revenue")

    fig, ax = plt.subplots(figsize=(6.4, 2.6))
    share = 100 * f.subscription_revenue / f.total_revenue
    ax.bar(f.month, share, color=LEAF, width=0.6, label="Gói định kỳ")
    ax.bar(f.month, 100 - share, bottom=share, color=LINE, width=0.6, label="Món lẻ")
    ax.axhline(SUBSCRIPTION_TARGET_PCT, color=INK, linestyle="--", linewidth=1)
    ax.text(f.month.iloc[-1] + 0.45, SUBSCRIPTION_TARGET_PCT, f"mục tiêu {SUBSCRIPTION_TARGET_PCT}%", va="center",
            fontsize=8, color=INK)
    ax.set_ylim(0, 100)
    ax.set_xticks(f.month, [f"T{m}" for m in f.month])
    ax.set_ylabel("% doanh thu")
    ax.legend(frameon=False, loc="upper left", ncols=2, bbox_to_anchor=(0, 1.18))
    save(fig, "mix")

    fig, ax = plt.subplots(figsize=(6.4, 2.6))
    ax.plot(f.month, f.net_profit / 1e6, marker="o", color=LEAF, linewidth=2, label="Lợi nhuận ròng tháng")
    ax.plot(f.month, f.cumulative_cash_flow / 1e6, marker="o", color=INK, linewidth=2, label="Dòng tiền lũy kế")
    ax.axhline(0, color=CHILI, linewidth=1)
    ax.set_xticks(f.month, [f"T{m}" for m in f.month])
    ax.set_ylabel("Triệu ₫")
    ax.legend(frameon=False, loc="upper left", ncols=2, bbox_to_anchor=(0, 1.18))
    save(fig, "cashflow")

    top = marts["fct_product_performance"].nlargest(8, "revenue").iloc[::-1]
    colors = top.diet_type.map({"chay": LEAF, "man": "#7a8591", "gym": ACT})
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.barh(top.meal_name, top.revenue / 1e6, color=colors, height=0.6)
    ax.set_xlabel("Triệu ₫")
    ax.grid(axis="y", visible=False)
    save(fig, "products")
    return charts


CHART_TITLES = {
    "revenue": ("Doanh thu thực tế và kế hoạch", "Cột đen là thực tế, vạch vàng là kế hoạch Bảng 7.3."),
    "mix": ("Cơ cấu doanh thu theo kênh", "Phần xanh là gói định kỳ; nét đứt là mục tiêu."),
    "cashflow": ("Lợi nhuận và dòng tiền lũy kế", "Đường đen chạm vạch đỏ là hòa vốn vốn đầu tư ban đầu."),
    "products": ("8 món và gói có doanh thu cao nhất", "Tính trên cả kỳ dữ liệu. Xanh: Chay, xám: Mặn cân bằng, vàng: Gym."),
}


def render_html(insight: Insight, months: tuple[int, int], image_src: dict[str, str], note: str = "") -> str:
    """HTML theo bảng (table) và CSS inline để Gmail, Outlook hiển thị giống nhau.
    image_src: {tên biểu đồ: 'cid:...' khi gửi, hoặc data URI khi xem trước}."""
    k_fin = "".join(f"<li style='margin:0 0 8px'>{escape(x)}</li>" for x in insight.findings)
    k_act = "".join(f"<li style='margin:0 0 8px'>{escape(x)}</li>" for x in insight.actions)
    charts = "".join(
        f"<tr><td style='padding:16px 24px 0'><div style='font-weight:700;font-size:15px;color:{INK}'>"
        f"{escape(CHART_TITLES[name][0])}</div><img src='{src}' width='592' alt='{escape(CHART_TITLES[name][0])}' "
        f"style='display:block;width:100%;max-width:592px;height:auto;margin:8px 0 4px'>"
        f"<div style='font-size:12px;color:{MUTED}'>{escape(CHART_TITLES[name][1])}</div></td></tr>"
        for name, src in image_src.items())
    note_html = (f"<tr><td style='padding:16px 24px 0'><div style='border-left:3px solid {ACT};padding:8px 12px;"
                 f"background:#fbf6ea;font-size:14px;white-space:pre-line'>{escape(note)}</div></td></tr>") if note else ""
    lo, hi = months
    return f"""<!DOCTYPE html><html lang="vi"><body style="margin:0;background:#e9ecef">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#e9ecef"><tr><td align="center" style="padding:24px 8px">
<table role="presentation" width="640" cellpadding="0" cellspacing="0" style="width:100%;max-width:640px;background:#ffffff;border:1px solid {LINE};font-family:'Segoe UI',Arial,sans-serif;color:{INK};font-size:14px;line-height:1.55">
<tr><td style="background:{INK};padding:16px 24px;color:#ffffff">
  <div style="font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:{ACT};font-weight:700">FITMEAL · Báo cáo phân tích</div>
  <div style="font-size:22px;font-weight:700;margin-top:4px">{escape(insight.title)}</div>
  <div style="font-size:12px;color:#c3cad2;margin-top:2px">Tháng {lo} đến tháng {hi} · gửi ngày {datetime.now():%d/%m/%Y}</div>
</td></tr>
<tr><td style="padding:20px 24px 0">Chào anh/chị,<br>Dưới đây là phần tóm tắt tình hình kinh doanh từ số liệu đã chốt trong kho dữ liệu.</td></tr>
{note_html}
<tr><td style="padding:16px 24px 0"><div style="font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:{MUTED};font-weight:700">Tóm tắt</div>
  <div style="font-size:16px;font-weight:600;margin-top:4px">{escape(insight.headline)}</div></td></tr>
<tr><td style="padding:16px 24px 0"><div style="font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:{MUTED};font-weight:700">Điểm chính</div>
  <ul style="padding-left:20px;margin:8px 0 0">{k_fin}</ul></td></tr>
{charts}
<tr><td style="padding:20px 24px 0"><div style="font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:{MUTED};font-weight:700">Đề xuất</div>
  <ol style="padding-left:20px;margin:8px 0 0">{k_act}</ol></td></tr>
<tr><td style="padding:20px 24px 24px;font-size:12px;color:{MUTED};border-top:1px solid #e3e7eb">
  Ghi chú dữ liệu: số liệu mô phỏng của dự án học tập. Doanh thu chỉ tính đơn đã thanh toán, không gồm phí giao.
  Tiền tính bằng đồng (ví dụ {vnd(65000)}). File CSV đính kèm là bảng số gốc.<br>Nhóm Data FITMEAL
</td></tr></table></td></tr></table></body></html>"""


def preview_html(marts: dict[str, pd.DataFrame], months: tuple[int, int], note: str = "") -> str:
    """Bản xem trước trong dashboard: ảnh dạng data URI thay cho cid."""
    charts = render_charts(marts, months)
    src = {name: "data:image/png;base64," + base64.b64encode(png).decode() for name, png in charts.items()}
    return render_html(build_insights(marts, months), months, src, note)


def send_insight_report(marts: dict[str, pd.DataFrame], months: tuple[int, int], recipient: str, note: str = "") -> str:
    """Gửi thư insight kèm biểu đồ và CSV. Chỉ gửi tới ADMIN_EMAIL_ALLOWLIST; ghi audit như MCP server."""
    insight = build_insights(marts, months)
    target = server.allowed_recipient(recipient)
    if target is None:
        server.audit("email_refused", recipient=recipient.strip().lower(), title=insight.title)
        return "Từ chối: email nhận không nằm trong danh sách Admin."
    export_dir = os.getenv("REPORT_EXPORT_DIR", "./reports_exported")
    os.makedirs(export_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    lo, hi = months
    csv_path = os.path.join(export_dir, f"fitmeal_insight_{stamp}.csv")
    plan = marts["fct_plan_vs_actual"]
    plan[(plan.month >= lo) & (plan.month <= hi)].to_csv(csv_path, index=False, encoding="utf-8-sig")
    charts = render_charts(marts, months)
    cids = {name: make_msgid(domain="fitmeal.local") for name in charts}
    html = render_html(insight, months, {name: "cid:" + cid[1:-1] for name, cid in cids.items()}, note)
    with open(csv_path.replace(".csv", ".html"), "w", encoding="utf-8") as f:
        f.write(html)
    if not server.smtp_ready():
        server.audit("report_exported", recipient=target, title=insight.title, file=csv_path)
        return f"Đã xuất {csv_path}; chưa gửi Email vì thiếu cấu hình SMTP trong .env."

    message = EmailMessage()
    message["Subject"] = f"[FITMEAL] {insight.title} ({datetime.now():%d/%m/%Y})"
    message["From"] = os.environ["SMTP_USER"]
    message["To"] = target
    message.set_content(insight.headline + "\n\n" + "\n".join("- " + x for x in insight.findings)
                        + "\n\nĐề xuất:\n" + "\n".join("- " + x for x in insight.actions))
    message.add_alternative(html, subtype="html")
    html_part = message.get_payload()[1]
    for name, png in charts.items():
        html_part.add_related(png, maintype="image", subtype="png", cid=cids[name], filename=f"{name}.png")
    with open(csv_path, "rb") as f:
        message.add_attachment(f.read(), maintype="text", subtype="csv", filename=os.path.basename(csv_path))
    try:
        server.smtp_send(message)
    except (smtplib.SMTPException, OSError) as error:  # báo lỗi cho Admin thay vì làm sập dashboard
        server.audit("email_error", recipient=target, title=insight.title, error=str(error))
        return f"Đã xuất {csv_path} nhưng gửi Email lỗi: {error}"
    server.audit("report_emailed", recipient=target, title=insight.title, file=csv_path)
    return f"Đã gửi báo cáo insight tới {target}."
