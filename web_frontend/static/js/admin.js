// Trang quản trị: tổng quan, Trợ lý, đơn hàng (6 bước), món ăn, gói, khách hàng, feedback, truy xuất lô
const CHANNEL_LABELS = { website: "Website", grabfood: "GrabFood", shopeefood: "ShopeeFood" };
const NUMBER = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
const SEGMENT_LABELS = { student: "Sinh viên", office: "Văn phòng", gym: "Tập gym", other: "Khác" };
let orderPage = 1;
let currentOrder = null;

function showError(error) {
  $("#adminError").textContent = error ? error.message : "";
  $("#adminError").classList.toggle("d-none", !error);
}

function table(headers, rows) {
  return el("table", { className: "table table-sm align-middle mb-0" },
    el("thead", {}, el("tr", {}, ...headers.map((header) => el("th", {}, header)))),
    el("tbody", {}, ...(rows.length ? rows.map((row) => el("tr", {}, ...row.map((cell) => el("td", {}, cell ?? ""))))
      : [el("tr", {}, el("td", { colSpan: headers.length, className: "text-center text-muted py-3" }, "Không có dữ liệu"))])));
}

function meter(label, valueText, ratio, top = false) {
  return el("div", { className: "mb-2" },
    el("div", { className: "d-flex justify-content-between small" }, el("span", {}, label), el("b", {}, valueText)),
    el("div", { className: "meter" }, el("span", { className: top ? "top" : "", style: `width:${Math.max(ratio * 100, 2)}%` })));
}

const scrollTable = (headers, rows) => el("div", { className: "table-responsive" }, table(headers, rows));

// Thanh phân trang dùng chung cho mọi danh sách trả về {items, total, page, page_size}
function pager(data, unit, go) {
  const pages = Math.max(1, Math.ceil(data.total / data.page_size));
  const button = (label, target, disabled, name) => el("li", { className: `page-item ${disabled ? "disabled" : ""}` },
    el("button", { className: "page-link", disabled, ariaLabel: name, onclick: () => go(target) }, label));
  return el("nav", { className: "d-flex justify-content-between align-items-center flex-wrap gap-2 mt-2" },
    el("span", { className: "small text-muted" }, `${NUMBER.format(data.total)} ${unit} · trang ${data.page}/${NUMBER.format(pages)}`),
    el("ul", { className: "pagination mb-0" },
      button("‹", data.page - 1, data.page <= 1, "Trang trước"),
      el("li", { className: "page-item active" }, el("span", { className: "page-link" }, String(data.page))),
      button("›", data.page + 1, data.page >= pages, "Trang sau")));
}

/* ---- Tổng quan: dashboard theo dõi ---- */
const SUBSCRIPTION_TARGET = 60; // % doanh thu từ gói định kỳ (mục tiêu 60/40)
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const charts = {};
const pct = (n) => `${NUMBER.format(n)}%`;
const million = (n) => `${NUMBER.format(n / 1e6)} tr`;
const monthNo = (key) => Number(key.slice(5));

function drawChart(id, config) {
  if (!window.Chart) return; // CDN chưa tải được: các số KPI vẫn hiện
  charts[id]?.destroy();
  charts[id] = new Chart($(`#${id}`), config);
}

function setKpi(id, value, sub = "", trend = 0) {
  $(`#${id}`).textContent = value;
  const node = $(`#${id}Sub`);
  node.textContent = sub;
  node.className = `kpi-sub ${trend > 0 ? "up" : trend < 0 ? "down" : ""}`;
}

function chartDefaults() {
  if (!window.Chart) return;
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.color = css("--muted");
  Chart.defaults.borderColor = "#e3e7eb";
  Chart.defaults.maintainAspectRatio = false;
  Chart.defaults.animation.duration = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 400;
  Chart.defaults.plugins.legend.labels.boxWidth = 12;
}

async function overview() {
  const data = await api("/api/admin/dashboard");
  chartDefaults();
  const ink = css("--ink"), leaf = css("--leaf"), act = css("--act"), line = css("--line");
  const thisMonth = new Date().toLocaleDateString("sv").slice(0, 7);
  // Biểu đồ xu hướng chỉ lấy tháng đã kết thúc: tháng đang chạy mới vài ngày sẽ kéo đường xuống sai; tháng này xem ở KPI
  const months = data.monthly_revenue.filter((m) => m.month < thisMonth);
  const lastFull = [...months].reverse().find((m) => m.month < thisMonth); // tháng gần nhất đã kết thúc
  const prevFull = lastFull && months[months.indexOf(lastFull) - 1];
  const labels = months.map((m) => `T${monthNo(m.month)}/${m.month.slice(2, 4)}`);

  // KPI: tháng đang chạy chưa đủ ngày nên phần so sánh dùng tháng gần nhất đã kết thúc
  const growth = lastFull && prevFull?.revenue ? 100 * (lastFull.revenue - prevFull.revenue) / prevFull.revenue : 0;
  setKpi("revMonth", money(data.revenue_month), lastFull
    ? `Tháng ${monthNo(lastFull.month)}: ${million(lastFull.revenue)}, ${growth >= 0 ? "+" : ""}${pct(growth)} so với tháng trước` : "", growth);
  setKpi("revDay", money(data.revenue_today), `${NUMBER.format(data.orders_today)} đơn hôm nay`);
  setKpi("aovMonth", lastFull?.orders ? money(lastFull.revenue / lastFull.orders) : "–",
    lastFull ? `Tháng ${monthNo(lastFull.month)}, đơn đã thanh toán` : "");
  const share = lastFull?.revenue ? 100 * lastFull.subscription / lastFull.revenue : 0;
  setKpi("subShare", pct(share), `Mục tiêu ${SUBSCRIPTION_TARGET}% · tháng ${lastFull ? monthNo(lastFull.month) : ""}`,
    share >= SUBSCRIPTION_TARGET ? 1 : -1);
  setKpi("cntDay", NUMBER.format(data.orders_today), `${NUMBER.format(data.pending_orders)} đơn chờ thanh toán`);
  setKpi("cntOpen", NUMBER.format(data.open_orders), "Chưa tới bước Đã giao");
  setKpi("cntSubs", NUMBER.format(data.active_subscriptions), `${NUMBER.format(data.customers)} khách hàng`);
  setKpi("cntFeedback", NUMBER.format(data.new_feedbacks), data.new_feedbacks ? "Xem ở tab Phản hồi" : "Đã xử lý hết",
    data.new_feedbacks ? -1 : 0);
  $("#dashUpdated").textContent = `Cập nhật lúc ${new Date().toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}`;

  const moneyTicks = { callback: (v) => million(v) };
  const moneyTip = { callbacks: { label: (c) => `${c.dataset.label}: ${money(c.parsed.y)}` } };
  drawChart("chRevenue", {
    data: { labels, datasets: [
      { type: "bar", label: "Thực tế", data: months.map((m) => m.revenue), borderRadius: 4, order: 2, backgroundColor: ink },
      { type: "line", label: "Kế hoạch", data: months.map((m) => m.planned), borderColor: act, backgroundColor: act,
        borderWidth: 3, pointRadius: 3, order: 1 },
    ] },
    options: { scales: { y: { beginAtZero: true, ticks: moneyTicks } }, plugins: { tooltip: moneyTip } },
  });
  drawChart("chDiet", {
    type: "doughnut",
    data: { labels: data.revenue_by_diet.map((d) => DIET_LABELS[d.diet] || d.diet),
      datasets: [{ data: data.revenue_by_diet.map((d) => d.revenue), backgroundColor: data.revenue_by_diet.map((d) => ({ chay: leaf, man: css("--rim"), gym: act })[d.diet] || line), borderColor: "#fff", borderWidth: 2 }] },
    options: { cutout: "62%", plugins: { legend: { position: "bottom" }, tooltip: { callbacks: { label: (c) => {
      const total = c.dataset.data.reduce((a, b) => a + b, 0);
      return `${c.label}: ${money(c.parsed)} (${pct(100 * c.parsed / total)})`;
    } } } } },
  });
  drawChart("chMix", {
    data: { labels, datasets: [
      { type: "bar", label: "Gói định kỳ", data: months.map((m) => (m.revenue ? 100 * m.subscription / m.revenue : 0)), backgroundColor: leaf, stack: "s" },
      { type: "bar", label: "Món lẻ", data: months.map((m) => (m.revenue ? 100 * m.retail / m.revenue : 0)), backgroundColor: line, stack: "s" },
      { type: "line", label: `Mục tiêu ${SUBSCRIPTION_TARGET}%`, data: months.map(() => SUBSCRIPTION_TARGET), borderColor: ink,
        borderDash: [5, 4], borderWidth: 1.5, pointRadius: 0 },
    ] },
    options: { scales: { x: { stacked: true }, y: { stacked: true, max: 100, ticks: { callback: (v) => `${v}%` } } },
      plugins: { tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${pct(c.parsed.y)}` } } } },
  });
  drawChart("chProfit", {
    data: { labels, datasets: [
      { type: "bar", label: "Lãi gộp", data: months.map((m) => m.gross_profit), backgroundColor: leaf, borderRadius: 4, yAxisID: "y" },
      { type: "line", label: "Số đơn", data: months.map((m) => m.orders), borderColor: ink, backgroundColor: ink, pointRadius: 3, yAxisID: "y1" },
    ] },
    options: { scales: { y: { beginAtZero: true, ticks: moneyTicks }, y1: { beginAtZero: true, position: "right", grid: { display: false } } },
      plugins: { tooltip: { callbacks: { label: (c) => (c.dataset.yAxisID === "y1"
        ? `Số đơn: ${NUMBER.format(c.parsed.y)}` : `Lãi gộp: ${money(c.parsed.y)}`) } } } },
  });
  drawChart("chTop", {
    type: "bar",
    data: { labels: data.top_meals.map((m) => m.name),
      datasets: [{ label: "Phần đã bán", data: data.top_meals.map((m) => m.portions), backgroundColor: ink, borderRadius: 4 }] },
    options: { indexAxis: "y", plugins: { legend: { display: false }, tooltip: { callbacks: {
      label: (c) => `${NUMBER.format(c.parsed.x)} phần · ${money(data.top_meals[c.dataIndex].revenue)}` } } } },
  });
  drawChart("chChannel", {
    type: "bar",
    data: { labels: data.revenue_by_channel.map((c) => CHANNEL_LABELS[c.channel] || c.channel),
      datasets: [{ label: "Doanh thu", data: data.revenue_by_channel.map((c) => c.revenue), backgroundColor: [ink, leaf, act], borderRadius: 4 }] },
    options: { scales: { y: { beginAtZero: true, ticks: moneyTicks } }, plugins: { legend: { display: false }, tooltip: moneyTip } },
  });
  drawChart("chPlans", {
    type: "bar",
    data: { labels: data.subscriptions_by_plan.map((p) => DIET_LABELS[p.plan] || p.plan),
      datasets: [{ label: "Tỷ lệ gia hạn", data: data.subscriptions_by_plan.map((p) => p.renewal_rate_pct), backgroundColor: leaf, borderRadius: 4 }] },
    options: { scales: { y: { beginAtZero: true, max: 100, ticks: { callback: (v) => `${v}%` } } },
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => {
        const p = data.subscriptions_by_plan[c.dataIndex];
        return [`Gia hạn ${pct(p.renewal_rate_pct)} · ${p.active} gói đang chạy`,
          `Giá TB ${money(p.avg_daily_price)}/ngày (chuẩn ${money(p.standard_daily_price)})`];
      } } } } },
  });
  $("#planNote").textContent = "Tỷ lệ gia hạn = gói được gia hạn / gói đã thanh toán.";

  const statusTotal = Object.values(data.order_status).reduce((a, b) => a + b, 0) || 1;
  $("#orderStatus").replaceChildren(...["paid", "pending", "cancelled"].map((key) => meter(STATUS_LABELS[key],
    `${NUMBER.format(data.order_status[key] || 0)} đơn`, (data.order_status[key] || 0) / statusTotal, key === "cancelled")));
  $("#lowStock").replaceChildren(...(data.low_stock.length ? data.low_stock.map((m) =>
    el("div", { className: "d-flex justify-content-between" }, el("span", {}, m.name),
      el("b", { className: m.stock === 0 ? "text-danger" : "" }, m.stock === 0 ? "hết hàng" : `còn ${m.stock}`)))
    : [el("span", { className: "text-muted" }, "Không có món nào sắp hết.")]));
}
$("#dashReload").addEventListener("click", () => overview().catch(showError));

const aiOff = AI_MODE === "off";
$("#aiOn").classList.toggle("d-none", aiOff);
$("#aiOff").classList.toggle("d-none", !aiOff);

// Kết quả MCP trả tên cột kỹ thuật (snake_case); đổi sang nhãn tiếng Việt và định dạng theo loại giá trị
const AI_LABELS = {
  revenue_mix: "Tỷ trọng doanh thu", total_revenue: "Tổng doanh thu", subscription_pct: "Gói định kỳ",
  retail_pct: "Món lẻ", total_net_profit: "Lợi nhuận ròng", platform_fee: "Phí nền tảng", shipping_fee: "Phí giao",
  revenue_by_diet: "Doanh thu theo chế độ ăn", diet_type: "Chế độ", plan_type: "Gói", revenue: "Doanh thu",
  gross_profit: "Lãi gộp", gross_margin_pct: "Biên lãi gộp", first_profitable_month: "Tháng đầu có lãi",
  month_10_cumulative_cash_flow: "Dòng tiền lũy kế tháng 10", business_targets: "Mục tiêu kinh doanh",
  initial_investment_vnd: "Vốn đầu tư ban đầu", operating_breakeven_month: "Tháng hòa vốn vận hành",
  payback_month: "Tháng hoàn vốn", month_10_target_revenue_vnd: "Doanh thu mục tiêu tháng 10",
  target_subscription_pct: "Mục tiêu gói định kỳ", target_retail_pct: "Mục tiêu món lẻ",
  month: "Tháng", actual_revenue: "Doanh thu thực tế", planned_revenue: "Doanh thu kế hoạch", revenue_diff: "Chênh doanh thu",
  actual_variable_cost: "Biến phí thực tế", planned_variable_cost: "Biến phí kế hoạch", variable_cost_diff: "Chênh biến phí",
  actual_net_profit: "Lợi nhuận thực tế", planned_net_profit: "Lợi nhuận kế hoạch", net_profit_diff: "Chênh lợi nhuận",
  actual_cash_flow: "Dòng tiền lũy kế thực tế", planned_cumulative_cash_flow: "Dòng tiền lũy kế kế hoạch",
  cash_flow_diff: "Chênh dòng tiền", by_plan: "Theo từng gói", active_subscriptions: "Gói đang chạy",
  daily_meals_to_cook: "Suất cần nấu mỗi ngày", paid_subscriptions: "Gói đã thanh toán", renewed_subscriptions: "Gói gia hạn",
  renewal_rate_pct: "Tỷ lệ gia hạn", customers: "Số khách", avg_revenue_per_customer: "Doanh thu TB mỗi khách",
  estimated_clv: "CLV ước tính", overall_renewal_rate_pct: "Tỷ lệ gia hạn chung", clv_assumption: "Cách tính CLV",
  active_subscription_demand: "Suất cho gói đang chạy", kind: "Loại", meal_id: "Mã món", item_name: "Món / gói",
  quantity: "Số lượng", total_daily_meals_to_cook: "Tổng suất cần nấu", low_stock_warnings: "Món sắp hết",
  meal_name: "Món", meal_type: "Loại", category: "Nhóm", quantity_sold: "Đã bán", avg_rating: "Điểm TB",
  review_count: "Lượt đánh giá",
};
const AI_VALUES = { ...DIET_LABELS, retail: "Món lẻ", subscription: "Gói định kỳ", suat_goi: "Suất gói", sap_het: "Sắp hết" };
const aiLabel = (key) => AI_LABELS[key] || key.replaceAll("_", " ");
const MONEY_KEY = /revenue|profit|price|fee|cost|clv|cash_flow|investment|_diff$/i;
function cellText(value, key = "") {
  if (value === null || value === undefined) return "—";
  if (typeof value !== "number") return AI_VALUES[value] || String(value);
  if (/pct$/.test(key)) return `${NUMBER.format(value)} %`;
  if (key === "month" || /_month$/.test(key)) return `Tháng ${value}`;
  if (MONEY_KEY.test(key)) return money(value);
  return NUMBER.format(value);
}
const isRecords = (value) => Array.isArray(value) && value.length && typeof value[0] === "object";

function recordsTable(rows) {
  const headers = Object.keys(rows[0]);
  return el("div", { className: "table-responsive mb-2" }, table(headers.map(aiLabel), rows.map((row) => headers.map((key) => cellText(row[key], key)))));
}

function aiResult(text) {
  // Kết quả tool là JSON: danh sách bản ghi thành bảng; object thì mỗi danh sách con một bảng, giá trị đơn thành dòng chữ
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    return el("pre", { className: "ai-result mb-0" }, text);
  }
  if (isRecords(data)) return recordsTable(data);
  if (data && typeof data === "object" && !Array.isArray(data)) {
    return el("div", {}, ...Object.entries(data).map(([key, value]) => {
      if (isRecords(value)) return el("div", {}, el("div", { className: "fw-bold small mt-2" }, aiLabel(key)), recordsTable(value));
      if (value && typeof value === "object") return el("div", {}, el("div", { className: "fw-bold small mt-2" }, aiLabel(key)), recordsTable([value]));
      return el("div", { className: "small" }, el("b", {}, `${aiLabel(key)}: `), cellText(value, key));
    }));
  }
  return el("pre", { className: "ai-result mb-0" }, JSON.stringify(data, null, 2));
}

$("#aiAsk").classList.toggle("d-none", AI_MODE !== "claude");

async function askAssistant(body) {
  $("#aiOut").textContent = AI_MODE === "claude" ? "Claude đang gọi công cụ MCP để phân tích..." : "Đang truy vấn kho dữ liệu qua MCP...";
  try {
    const data = await api("/api/admin/ai-analyze", {
      method: "POST", body: { ...body, send_email: $("#aiEmail").checked, admin_email: $("#aiEmailTo").value },
    });
    const status = data.email_sent_status ? el("div", { className: "alert alert-info py-1 small" }, `Báo cáo: ${data.email_sent_status}`) : "";
    if (data.mode === "claude") {
      $("#aiOut").replaceChildren(status, el("pre", { className: "ai-result mb-1" }, data.analysis_markdown),
        el("div", { className: "small text-muted" }, `Công cụ đã gọi: ${data.tools_used.join(", ") || "không có"} · ${data.model}`));
    } else {
      $("#aiOut").replaceChildren(status, aiResult(data.result));
    }
  } catch (error) {
    $("#aiOut").textContent = error.message;
  }
}

$("#presets").addEventListener("click", (event) => {
  const button = event.target.closest("[data-preset]");
  if (button) askAssistant({ preset: button.dataset.preset });
});
$("#aiAsk").addEventListener("submit", (event) => {
  event.preventDefault();
  askAssistant({ prompt: $("#aiPrompt").value });
});

/* ---- Đơn hàng ---- */
$("#oStatus").replaceChildren(el("option", { value: "" }, "Mọi bước xử lý"),
  ...STEPS.map((step, i) => el("option", { value: step }, STEP_LABELS[i])));

async function orders() {
  const params = new URLSearchParams({ page: orderPage });
  if ($("#oSearch").value.trim()) params.set("q", $("#oSearch").value.trim());
  if ($("#oPay").value) params.set("status", $("#oPay").value);
  if ($("#oStatus").value) params.set("fulfillment_status", $("#oStatus").value);
  const data = await api(`/api/admin/orders?${params}`);
  $("#oBody").replaceChildren(...(data.items.length ? data.items.map((order) => el("tr", {},
    el("td", {}, el("b", {}, `#${order.id}`)), el("td", {}, order.customer || ""),
    el("td", {}, new Date(order.created_at).toLocaleDateString("vi-VN")), el("td", {}, CHANNEL_LABELS[order.sales_channel]),
    el("td", { className: "text-end" }, money(order.total_price)),
    el("td", {}, el("span", { className: `badge ${order.status === "paid" ? "text-bg-success" : order.status === "cancelled" ? "text-bg-secondary" : "text-bg-warning"}` }, STATUS_LABELS[order.status])),
    el("td", {}, STEP_LABELS[STEPS.indexOf(order.fulfillment_status)]),
    el("td", {}, el("button", { className: "btn btn-sm btn-outline-secondary", onclick: () => openOrder(order) }, "Chi tiết"))))
    : [el("tr", {}, el("td", { colSpan: 8, className: "text-center text-muted py-4" }, "Không có đơn nào khớp bộ lọc."))]));
  $("#orderPager").replaceChildren(pager(data, "đơn", (target) => { orderPage = target; orders().catch(showError); }));
}

function openOrder(order) {
  currentOrder = order;
  $("#omTitle").textContent = `Đơn #${order.id} – ${order.customer || "khách"}`;
  $("#omBody").replaceChildren(tracker(order.fulfillment_status),
    table(["Món", "Tùy chọn", "SL", "Đơn giá"], order.items.map((item) =>
      [item.name || "", item.options || "", String(item.quantity), money(item.unit_price)])),
    el("p", { className: "small mt-2 mb-1" }, `Giao ${(order.delivery_time_slot || "").replace("-", "–")} tới ${order.delivery_address || "(đã ẩn)"}`),
    el("p", { className: "small mb-1" }, `Thanh toán: ${PAYMENT_LABELS[order.payment_method] || order.payment_method || "—"} · ${STATUS_LABELS[order.status]}`),
    el("div", { className: "d-flex justify-content-between fw-bold" }, el("span", {}, "Tổng (gồm phí giao, đã trừ giảm giá)"),
      el("span", { className: "price" }, money(order.total_price))));
  const step = STEPS.indexOf(order.fulfillment_status);
  const unpaid = order.status === "pending" && order.payment_method !== "cod"; // COD xử lý trước, thu tiền khi giao
  const done = step >= STEPS.length - 1 || order.status === "cancelled";
  $("#omNext").disabled = done || unpaid;
  $("#omNext").textContent = order.status === "cancelled" ? "Đơn đã hủy" : done ? "Đơn đã hoàn tất"
    : unpaid ? "Chờ khách thanh toán" : `Chuyển sang “${STEP_LABELS[step + 1]}”`;
  bootstrap.Modal.getOrCreateInstance($("#orderModal")).show();
}

$("#omNext").addEventListener("click", async () => {
  const next = STEPS[STEPS.indexOf(currentOrder.fulfillment_status) + 1];
  try {
    const result = await api(`/api/admin/orders/${currentOrder.id}/status`, { method: "PATCH", body: { fulfillment_status: next } });
    Object.assign(currentOrder, result); // COD giao xong thì server trả status "paid"
    openOrder(currentOrder);
    toast(`Đơn #${currentOrder.id}: ${STEP_LABELS[STEPS.indexOf(next)]}`);
    orders().catch(showError);
  } catch (error) {
    toast(error.message);
  }
});

let searchTimer;
$("#oSearch").addEventListener("input", () => { clearTimeout(searchTimer); searchTimer = setTimeout(() => { orderPage = 1; orders().catch(showError); }, 300); });
$("#oPay").addEventListener("change", () => { orderPage = 1; orders().catch(showError); });
$("#oStatus").addEventListener("change", () => { orderPage = 1; orders().catch(showError); });

/* ---- Món ăn ---- */
const NUMBER_FIELDS = ["new_price", "old_price", "calories", "protein_g", "carbs_g", "fat_g", "stock", "cogs_estimate"];
let editingMeal = null;

function fillMealForm(meal) {
  editingMeal = meal;
  $("#mealFormTitle").textContent = meal ? `Sửa món #${meal.id}` : "Thêm món mới";
  for (const input of $("#mealForm").elements) {
    if (input.name) input.value = meal ? meal[input.name] ?? "" : "";
  }
  if (!meal) $("#mealForm").elements.diet_type.value = "man";
  $("#mealForm").scrollIntoView({ behavior: "smooth" });
}

async function meals() {
  const rows = await api("/api/admin/meals");
  $("#typeList").replaceChildren(...[...new Set(rows.map((m) => m.category))].map((c) => el("option", { value: c })));
  $("#mealBody").replaceChildren(...rows.map((meal) => el("tr", {},
    el("td", {}, String(meal.id)), el("td", {}, meal.name, el("div", { className: "small text-muted" }, meal.category)),
    el("td", {}, DIET_LABELS[meal.diet_type]), el("td", { className: "text-end" }, money(meal.old_price)),
    el("td", { className: "text-end" }, money(meal.new_price)),
    el("td", { className: `text-end ${meal.stock < 10 ? "text-danger fw-bold" : ""}` }, String(meal.stock)),
    el("td", { className: "text-end text-nowrap" },
      el("button", { className: "btn btn-sm btn-outline-secondary me-1", onclick: () => fillMealForm(meal) }, "Sửa"),
      el("button", {
        className: "btn btn-sm btn-outline-danger",
        onclick: async () => {
          if (!confirm(`Xóa món ${meal.name}?`)) return;
          try {
            await api(`/api/admin/meals/${meal.id}`, { method: "DELETE" });
            meals();
          } catch (error) {
            toast(error.message);
          }
        },
      }, "Xóa")))));
}

$("#mealForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const body = Object.fromEntries(new FormData(event.target));
  for (const key of NUMBER_FIELDS) body[key] = Number(body[key]);
  body.meal_type = editingMeal?.meal_type || "retail";
  body.description = body.description || null;
  body.ingredients = editingMeal?.ingredients || null;
  try {
    await api(editingMeal ? `/api/admin/meals/${editingMeal.id}` : "/api/admin/meals", { method: editingMeal ? "PUT" : "POST", body });
    toast(editingMeal ? "Đã lưu món" : `Đã thêm món ${body.name}`);
    fillMealForm(null);
    meals();
  } catch (error) {
    toast(error.message);
  }
});
$("#mealReset").addEventListener("click", (event) => { event.preventDefault(); fillMealForm(null); });

/* ---- Gói, khách hàng, phản hồi, truy xuất lô ---- */
async function subscriptions(page = 1) {
  const data = await api(`/api/admin/subscriptions?page=${page}`);
  $("#subTable").replaceChildren(scrollTable(["#", "Gói", "Kỳ hạn", "Tổng", "Từ", "Đến", "Trạng thái", "Gia hạn từ"], data.items.map((s) =>
    [String(s.id), DIET_LABELS[s.plan_type], `${s.duration_days} ngày`, money(s.total_price), dateVN(s.start_date), dateVN(s.end_date),
      SUB_STATUS_LABELS[s.status] || s.status, s.renewed_from_id ? `#${s.renewed_from_id}` : ""])),
  pager(data, "gói", (target) => subscriptions(target).catch(showError)));
}

async function customers(page = 1) {
  const data = await api(`/api/admin/customers?page=${page}`);
  $("#customerTable").replaceChildren(scrollTable(["#", "Họ tên", "Email", "SĐT", "Phân khúc", "Điểm"], data.items.map((u) =>
    [String(u.id), u.full_name, u.email, u.phone, SEGMENT_LABELS[u.segment] || u.segment, NUMBER.format(u.loyalty_points)])),
  pager(data, "khách", (target) => customers(target).catch(showError)));
}

async function feedbacks(page = 1) {
  const data = await api(`/api/admin/feedbacks?page=${page}`);
  $("#feedbackTable").replaceChildren(scrollTable(["#", "Họ tên", "Chủ đề", "Nội dung", "Trạng thái", ""], data.items.map((f) => [
    String(f.id), f.full_name, f.subject, f.message, f.status === "new" ? "Mới" : "Đã phản hồi",
    f.status === "new" ? el("button", {
      className: "btn btn-sm btn-outline-secondary text-nowrap",
      onclick: async () => {
        try {
          await api(`/api/admin/feedbacks/${f.id}`, { method: "PATCH", body: { status: "replied" } });
          await feedbacks(page);
        } catch (error) {
          toast(error.message);
        }
      },
    }, "Đánh dấu đã phản hồi") : "",
  ])), pager(data, "phản hồi", (target) => feedbacks(target).catch(showError)));
}

$("#batchForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const rows = await api(`/api/admin/batches/${encodeURIComponent($("#batchCode").value.trim())}`);
    $("#batchTable").replaceChildren(table(["Đơn", "Khách", "SĐT", "Món", "SL", "Xử lý"], rows.map((r) =>
      [`#${r.order_id}`, r.customer, r.phone, r.meal, String(r.quantity), STEP_LABELS[STEPS.indexOf(r.fulfillment_status)]])));
  } catch (error) {
    showError(error);
  }
});

const PANELS = { overview, orders, meals, subscriptions, customers, feedbacks, batch: async () => {} };

$("#adminTabs").addEventListener("click", (event) => {
  const button = event.target.closest("[data-tab]");
  if (!button) return;
  document.querySelectorAll("#adminTabs .chip").forEach((chip) => chip.classList.toggle("on", chip === button));
  document.querySelectorAll("[data-panel]").forEach((panel) => { panel.hidden = panel.dataset.panel !== button.dataset.tab; });
  showError(null);
  PANELS[button.dataset.tab]().catch(showError);
});

overview().catch(showError);
