"""Dashboard Streamlit theo dõi kinh doanh FITMEAL và gửi báo cáo qua email.
Chạy từ thư mục gốc repo:  streamlit run data_platform/dashboard/app.py
Chỉ chạy trên máy Admin: dashboard không có đăng nhập, nhưng chỉ đọc bảng tổng hợp fct_* và
chỉ gửi email tới ADMIN_EMAIL_ALLOWLIST (kiểm ở server.export_and_email_report)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # để import được data_platform khi chạy bằng streamlit

import altair as alt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from data_platform.dashboard.data import (  # noqa: E402
    DIET_LABELS, SUBSCRIPTION_TARGET_PCT, allowlist, email_history, load_marts, overview, smtp_ready, vnd, vnd_short)
from data_platform.dashboard.insight_report import preview_html, send_insight_report  # noqa: E402

INK, LEAF, ACT, CHILI, MUTED, LINE = "#20262d", "#2f7d4f", "#e8a317", "#c8372d", "#545c66", "#c3cad2"
DIET_COLORS = alt.Scale(domain=list(DIET_LABELS.values()), range=[LEAF, "#7a8591", ACT])

st.set_page_config(page_title="FITMEAL · Theo dõi kinh doanh", page_icon="🍱", layout="wide")


@st.cache_data(ttl=300)
def marts() -> dict[str, pd.DataFrame]:
    return load_marts()


@st.cache_data(ttl=300, show_spinner="Đang vẽ bản xem trước…")
def cached_preview(lo: int, hi: int, note: str) -> str:
    return preview_html(marts(), (lo, hi), note)


def million(series: pd.Series) -> pd.Series:
    return (series / 1e6).round(1)


def chart(spec: alt.Chart, height: int = 300) -> None:
    st.altair_chart(spec.properties(height=height).configure_view(stroke=None)
                    .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor="#e3e7eb", domainColor=LINE),
                    width="stretch")


try:
    data = marts()
except FileNotFoundError as error:
    st.error(str(error))
    st.stop()

fin, plan = data["fct_monthly_financials"], data["fct_plan_vs_actual"]
products, subs, kitchen = data["fct_product_performance"], data["fct_subscription_metrics"], data["fct_kitchen_demand"]
last_month = int(fin.month.max())

# ---------- Thanh bên: bộ lọc ----------
with st.sidebar:
    st.markdown("### FITMEAL")
    st.caption("Số liệu mô phỏng, kế hoạch 10 tháng (Bảng 7.3).")
    months = st.slider("Khoảng tháng", 1, last_month, (1, last_month), format="Tháng %d")
    diets = st.multiselect("Chế độ ăn", list(DIET_LABELS), default=list(DIET_LABELS),
                           format_func=DIET_LABELS.get)
    if st.button("Tải lại số liệu", width="stretch"):
        marts.clear()
        st.rerun()

lo, hi = months
st.title("Theo dõi kinh doanh")
st.caption(f"Tháng {lo} đến tháng {hi}. Doanh thu chỉ tính đơn đã thanh toán, không gồm phí giao.")

tab_overview, tab_products, tab_subs, tab_kitchen, tab_email = st.tabs(
    ["Tổng quan", "Món và gói", "Gói định kỳ", "Bếp ngày mai", "Gửi báo cáo"])

# ---------- Tổng quan ----------
with tab_overview:
    k = overview(fin, plan, months)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Doanh thu", vnd_short(k["revenue"]),
              f"{vnd_short(k['revenue'] - k['planned_revenue'])} so với kế hoạch", border=True)
    c2.metric("Lợi nhuận ròng", vnd_short(k["net_profit"]),
              f"{vnd_short(k['net_profit'] - k['planned_net_profit'])} so với kế hoạch", border=True)
    c3.metric("Dòng tiền lũy kế cuối kỳ", vnd_short(k["cash_flow_end"]), border=True,
              help="Tính cả vốn đầu tư ban đầu. Số âm nghĩa là chưa hòa vốn.")
    c4.metric("Tỷ trọng gói định kỳ", f"{k['subscription_pct']:.1f}%".replace(".", ","),
              f"{k['subscription_pct'] - SUBSCRIPTION_TARGET_PCT:+.1f} điểm so với {SUBSCRIPTION_TARGET_PCT}%"
              .replace(".", ","), border=True)

    window = plan[(plan.month >= lo) & (plan.month <= hi)].assign(
        thuc_te=lambda d: million(d.actual_revenue), ke_hoach=lambda d: million(d.planned_revenue))
    left, right = st.columns(2)
    with left:
        st.subheader("Doanh thu thực tế và kế hoạch")
        x = alt.X("month:O", title="Tháng", axis=alt.Axis(labelAngle=0))
        bars = alt.Chart(window).mark_bar(color=INK, cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
            x, alt.Y("thuc_te:Q", title="Triệu ₫"),
            tooltip=[alt.Tooltip("month:O", title="Tháng"), alt.Tooltip("thuc_te:Q", title="Thực tế (triệu ₫)"),
                     alt.Tooltip("ke_hoach:Q", title="Kế hoạch (triệu ₫)")])
        target = alt.Chart(window).mark_tick(color=ACT, thickness=3, size=28).encode(x, alt.Y("ke_hoach:Q"))
        chart(bars + target)
        st.caption("Cột đen: thực tế. Vạch vàng: kế hoạch Bảng 7.3.")
    with right:
        st.subheader("Cơ cấu doanh thu: gói và món lẻ")
        f = fin[(fin.month >= lo) & (fin.month <= hi)]
        mix = pd.concat([
            pd.DataFrame({"month": f.month, "kenh": "Gói định kỳ", "thu_tu": 0, "trieu": million(f.subscription_revenue),
                          "ty_le": (100 * f.subscription_revenue / f.total_revenue).round(1)}),
            pd.DataFrame({"month": f.month, "kenh": "Món lẻ", "thu_tu": 1, "trieu": million(f.retail_revenue),
                          "ty_le": (100 * f.retail_revenue / f.total_revenue).round(1)})])
        stack = alt.Chart(mix).mark_bar().encode(
            alt.X("month:O", title="Tháng", axis=alt.Axis(labelAngle=0)),
            alt.Y("ty_le:Q", title="% doanh thu", stack="zero", scale=alt.Scale(domain=[0, 100])),
            alt.Color("kenh:N", title=None, scale=alt.Scale(domain=["Gói định kỳ", "Món lẻ"], range=[LEAF, LINE]),
                      legend=alt.Legend(orient="top")),
            alt.Order("thu_tu:Q"),  # gói nằm dưới để so thẳng với vạch mục tiêu 60%
            tooltip=[alt.Tooltip("month:O", title="Tháng"), alt.Tooltip("kenh:N", title="Kênh"),
                     alt.Tooltip("ty_le:Q", title="%"), alt.Tooltip("trieu:Q", title="Triệu ₫")])
        rule = alt.Chart(pd.DataFrame({"y": [SUBSCRIPTION_TARGET_PCT]})).mark_rule(
            color=INK, strokeDash=[4, 4]).encode(y="y:Q")
        chart(stack + rule)
        st.caption(f"Nét đứt: mục tiêu {SUBSCRIPTION_TARGET_PCT}% doanh thu đến từ gói định kỳ.")

    left, right = st.columns(2)
    with left:
        st.subheader("Lợi nhuận ròng và dòng tiền lũy kế")
        flow = pd.concat([
            pd.DataFrame({"month": f.month, "chi_so": "Lợi nhuận ròng tháng", "trieu": million(f.net_profit)}),
            pd.DataFrame({"month": f.month, "chi_so": "Dòng tiền lũy kế", "trieu": million(f.cumulative_cash_flow)})])
        lines = alt.Chart(flow).mark_line(point=True, strokeWidth=2.5).encode(
            alt.X("month:O", title="Tháng", axis=alt.Axis(labelAngle=0)), alt.Y("trieu:Q", title="Triệu ₫"),
            alt.Color("chi_so:N", title=None, legend=alt.Legend(orient="top"),
                      scale=alt.Scale(domain=["Lợi nhuận ròng tháng", "Dòng tiền lũy kế"], range=[LEAF, INK])),
            tooltip=[alt.Tooltip("month:O", title="Tháng"), alt.Tooltip("chi_so:N", title="Chỉ số"),
                     alt.Tooltip("trieu:Q", title="Triệu ₫")])
        zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=CHILI).encode(y="y:Q")
        chart(lines + zero)
        st.caption("Vạch đỏ là mốc 0: dòng tiền lũy kế chạm vạch này là hòa vốn vốn đầu tư ban đầu.")
    with right:
        st.subheader("Chi phí theo tháng")
        cost_cols = {"variable_cost_cogs": "Giá vốn món", "fixed_cost": "Chi phí cố định",
                     "shipping_fee": "Phí giao", "platform_fee": "Phí sàn"}
        costs = f.melt(id_vars="month", value_vars=list(cost_cols), var_name="loai", value_name="dong")
        costs = costs.assign(loai=costs.loai.map(cost_cols), trieu=million(costs.dong))
        chart(alt.Chart(costs).mark_bar().encode(
            alt.X("month:O", title="Tháng", axis=alt.Axis(labelAngle=0)), alt.Y("trieu:Q", title="Triệu ₫"),
            alt.Color("loai:N", title=None, legend=alt.Legend(orient="top"),
                      scale=alt.Scale(domain=list(cost_cols.values()), range=[INK, "#7a8591", ACT, CHILI])),
            tooltip=[alt.Tooltip("month:O", title="Tháng"), alt.Tooltip("loai:N", title="Khoản"),
                     alt.Tooltip("trieu:Q", title="Triệu ₫")]))

# ---------- Món và gói ----------
with tab_products:
    p = products[products.diet_type.isin(diets)].assign(
        che_do=lambda d: d.diet_type.map(DIET_LABELS), trieu=lambda d: million(d.revenue),
        loai=lambda d: d.meal_type.map({"subscription": "Gói", "retail": "Món lẻ"}))
    kind = st.segmented_control("Loại", ["Tất cả", "Món lẻ", "Gói"], default="Tất cả")
    if kind and kind != "Tất cả":
        p = p[p.loai == kind]
    if p.empty:
        st.info("Không có món hoặc gói nào khớp bộ lọc.")
    else:
        left, right = st.columns([3, 2])
        with left:
            st.subheader("Doanh thu theo món")
            chart(alt.Chart(p.nlargest(12, "revenue")).mark_bar(cornerRadiusEnd=3).encode(
                alt.X("trieu:Q", title="Triệu ₫"),
                alt.Y("meal_name:N", title=None, sort="-x", axis=alt.Axis(labelLimit=220, labelOverlap=False)),
                alt.Color("che_do:N", title=None, scale=DIET_COLORS, legend=alt.Legend(orient="top")),
                tooltip=[alt.Tooltip("meal_name:N", title="Món"), alt.Tooltip("trieu:Q", title="Triệu ₫"),
                         alt.Tooltip("quantity_sold:Q", title="Đã bán"),
                         alt.Tooltip("gross_margin_pct:Q", title="Biên lãi gộp %")]), height=420)
        with right:
            st.subheader("Bán chạy và biên lãi")
            chart(alt.Chart(p).mark_circle(opacity=0.85, stroke="white").encode(
                alt.X("quantity_sold:Q", title="Số suất đã bán"),
                alt.Y("gross_margin_pct:Q", title="Biên lãi gộp %", scale=alt.Scale(zero=False)),
                alt.Size("trieu:Q", title="Doanh thu (triệu ₫)", legend=None),
                alt.Color("che_do:N", title=None, scale=DIET_COLORS, legend=None),
                tooltip=[alt.Tooltip("meal_name:N", title="Món"), alt.Tooltip("quantity_sold:Q", title="Đã bán"),
                         alt.Tooltip("gross_margin_pct:Q", title="Biên lãi gộp %"),
                         alt.Tooltip("avg_rating:Q", title="Điểm đánh giá")]), height=420)
        table = p.sort_values("revenue", ascending=False).assign(
            revenue=lambda d: d.revenue.map(vnd),  # tiền viết kiểu Việt Nam: 65.000 ₫
            avg_rating=lambda d: d.avg_rating.map(lambda r: "–" if pd.isna(r) else f"{r:.1f} ★".replace(".", ",")))
        st.dataframe(
            table[["meal_name", "che_do", "loai", "quantity_sold", "revenue", "gross_margin_pct", "avg_rating", "stock"]],
            hide_index=True, width="stretch",
            column_config={
                "meal_name": "Món / gói", "che_do": "Chế độ", "loai": "Loại",
                "quantity_sold": st.column_config.NumberColumn("Đã bán"),
                "revenue": "Doanh thu",
                "gross_margin_pct": st.column_config.ProgressColumn("Biên lãi gộp", format="%.1f%%",
                                                                    min_value=0, max_value=100),
                "avg_rating": "Đánh giá",
                "stock": st.column_config.NumberColumn("Tồn kho")})

# ---------- Gói định kỳ ----------
with tab_subs:
    s = subs[subs.plan_type.isin(diets)].assign(goi=lambda d: d.plan_type.map(DIET_LABELS))
    if s.empty:
        st.info("Chọn ít nhất một chế độ ăn ở thanh bên.")
    else:
        paid, renewed = int(s.paid_subscriptions.sum()), int(s.renewed_subscriptions.sum())
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Gói đang chạy", int(s.active_subscriptions.sum()), border=True)
        c2.metric("Gói đã thanh toán", paid, border=True)
        c3.metric("Tỷ lệ gia hạn chung", f"{100 * renewed / paid:.1f}%".replace(".", ",") if paid else "–",
                  border=True)
        c4.metric("Doanh thu gói", vnd_short(float(s.revenue.sum())), border=True)
        left, right = st.columns(2)
        with left:
            st.subheader("Tỷ lệ gia hạn theo gói")
            chart(alt.Chart(s).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
                alt.X("goi:N", title=None, sort=list(DIET_LABELS.values()), axis=alt.Axis(labelAngle=0)),
                alt.Y("renewal_rate_pct:Q", title="% gia hạn"),
                alt.Color("goi:N", scale=DIET_COLORS, legend=None),
                tooltip=[alt.Tooltip("goi:N", title="Gói"), alt.Tooltip("renewal_rate_pct:Q", title="% gia hạn"),
                         alt.Tooltip("renewed_subscriptions:Q", title="Lượt gia hạn"),
                         alt.Tooltip("paid_subscriptions:Q", title="Gói đã trả tiền")]))
        with right:
            st.subheader("Giá trị vòng đời khách (CLV) ước tính")
            s2 = s.assign(clv=million(s.estimated_clv), arpc=million(s.avg_revenue_per_customer))
            chart(alt.Chart(s2).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
                alt.X("goi:N", title=None, sort=list(DIET_LABELS.values()), axis=alt.Axis(labelAngle=0)),
                alt.Y("clv:Q", title="Triệu ₫ mỗi khách"),
                alt.Color("goi:N", scale=DIET_COLORS, legend=None),
                tooltip=[alt.Tooltip("goi:N", title="Gói"), alt.Tooltip("clv:Q", title="CLV (triệu ₫)"),
                         alt.Tooltip("arpc:Q", title="Doanh thu TB/khách (triệu ₫)"),
                         alt.Tooltip("customers:Q", title="Số khách")]))
            st.caption("CLV = doanh thu trung bình mỗi khách / (1 − tỷ lệ gia hạn). Giả định của nhóm.")

# ---------- Bếp ngày mai ----------
with tab_kitchen:
    kd = kitchen[kitchen.diet_type.isin(diets)].assign(che_do=lambda d: d.diet_type.map(DIET_LABELS))
    goi, low = kd[kd.kind == "suat_goi"], kd[kd.kind == "sap_het"]
    left, right = st.columns(2)
    with left:
        st.subheader("Suất gói cần nấu mỗi ngày")
        st.metric("Tổng suất", int(goi.quantity.sum()), border=True)
        if not goi.empty:
            chart(alt.Chart(goi).mark_bar(cornerRadiusEnd=3).encode(
                alt.X("quantity:Q", title="Suất / ngày"), alt.Y("item_name:N", title=None, sort="-x"),
                alt.Color("che_do:N", scale=DIET_COLORS, legend=None),
                tooltip=[alt.Tooltip("item_name:N", title="Gói"), alt.Tooltip("quantity:Q", title="Suất")]), 200)
    with right:
        st.subheader("Món lẻ sắp hết hàng")
        if low.empty:
            st.success("Không có món nào sắp hết.")
        else:
            st.dataframe(low.sort_values("quantity")[["item_name", "che_do", "quantity"]], hide_index=True,
                         width="stretch", column_config={
                             "item_name": "Món", "che_do": "Chế độ",
                             "quantity": st.column_config.ProgressColumn("Còn lại (suất)", format="%d",
                                                                         min_value=0, max_value=10)})

# ---------- Gửi báo cáo ----------
with tab_email:
    recipients = allowlist()
    left, right = st.columns([3, 2])
    with left:
        st.subheader("Báo cáo insight gửi Admin")
        st.caption(f"Thư gồm tóm tắt, điểm chính, 4 biểu đồ và đề xuất cho tháng {lo} đến tháng {hi} "
                   "(đổi khoảng tháng ở thanh bên). Kèm file CSV kế hoạch so với thực tế.")
        note = st.text_area("Lời nhắn thêm ở đầu thư (không bắt buộc)", max_chars=600,
                            placeholder="Ví dụ: Gửi anh/chị số liệu để họp giao ban sáng thứ Hai.")
        if not recipients:
            st.warning("Chưa có email nào trong ADMIN_EMAIL_ALLOWLIST (file .env), nên chưa gửi được.")
        to = st.selectbox("Gửi tới", recipients, disabled=not recipients,
                          help="Chỉ chọn được email trong ADMIN_EMAIL_ALLOWLIST.")
        if not smtp_ready():
            st.info("Thiếu SMTP_USER hoặc SMTP_APP_PASSWORD trong .env: bấm gửi sẽ chỉ xuất file CSV và HTML.")
        if st.button("Gửi báo cáo", type="primary", disabled=not recipients):
            with st.status("Đang chuẩn bị báo cáo…", expanded=True) as status:
                st.write("Đọc bảng tổng hợp và viết nhận xét…")
                st.write("Vẽ 4 biểu đồ, xuất CSV, gửi qua Gmail…")
                result = send_insight_report(data, months, to, note)
                if result.startswith("Đã gửi"):
                    status.update(label=f"Đã gửi tới {to}", state="complete", expanded=False)
                    st.toast("Báo cáo đã được gửi.", icon="✉️")
                    st.balloons()
                elif result.startswith("Đã xuất"):
                    status.update(label="Đã xuất file, chưa gửi email", state="complete")
                else:
                    status.update(label="Không gửi được", state="error")
                st.write(result)
        st.markdown("##### Xem trước thư")
        st.iframe(cached_preview(lo, hi, note), height=900)
    with right:
        st.subheader("Lịch sử gửi")
        history = email_history()
        sent = int((history.action == "report_emailed").sum())
        refused = int(history.action.isin(["email_refused", "email_error"]).sum())
        c1, c2 = st.columns(2)
        c1.metric("Đã gửi", sent, border=True)
        c2.metric("Bị từ chối / lỗi", refused, border=True)
        labels = {"report_emailed": "Đã gửi", "email_refused": "Bị từ chối", "email_error": "Lỗi gửi",
                  "report_exported": "Chỉ xuất file"}
        st.dataframe(history.assign(action=history.action.map(labels))[["at", "action", "title", "recipient"]],
                     hide_index=True, width="stretch", height=420,
                     column_config={"at": "Thời điểm", "action": "Kết quả", "title": "Báo cáo", "recipient": "Tới"})
