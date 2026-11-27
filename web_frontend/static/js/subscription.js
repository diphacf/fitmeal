// Trang gói định kỳ: chọn gói → xem thực đơn cá nhân hóa theo chỉ số cơ thể → thêm vào giỏ (thanh toán ở trang Giỏ hàng)
let selected = null;
const SLOT_NAMES = { sang: "Sáng", trua: "Trưa", toi: "Tối" };
const NOT_IN_STATIC = "Tính năng này chạy ở bản đầy đủ trên Render";

// Giá từng gói: theo thể trạng tài khoản nếu đã có chỉ số, không thì theo thể trạng mẫu (giá chuẩn).
// Bản tĩnh không có backend nên dùng giá chuẩn.
async function loadQuotes() {
  try {
    const data = await api("/api/subscriptions/quotes");
    return { personal: Boolean(data.targets), targets: data.targets, byId: new Map(data.quotes.map((q) => [q.meal_id, q])) };
  } catch {
    return { personal: false, targets: null, byId: new Map() };
  }
}

function termPrice(meal, days, quote) {
  const standardDaily = Math.round(meal.new_price / days);
  if (!quote || !quote.personal) {
    return [el("div", { className: "plan-term-price" }, priceTag(meal)), el("small", {}, `${money(standardDaily)}/ngày`)];
  }
  return [
    el("div", { className: "plan-term-price" }, el("span", { className: "price text-nowrap" }, money(quote.total_price))),
    el("small", {}, `${money(quote.daily_price)}/ngày theo khẩu phần của bạn`)];
}

// Mỗi chế độ ăn một hàng: ảnh, mô tả, rồi 3 ngăn kỳ hạn 7/14/30 ngày
async function loadPlans() {
  try {
    const [packages, quotes] = await Promise.all([api("/api/meals?meal_type=subscription&size=9"), loadQuotes()]);
    $("#priceBasis").textContent = quotes.personal
      ? `Giá đã tính theo chỉ số cơ thể của bạn (${quotes.targets.calories} kcal, ${quotes.targets.protein_g} g đạm mỗi ngày): khẩu phần cần nhiều nguyên liệu hơn thì giá cao hơn, ít hơn thì rẻ hơn.`
      : "Giá đang tính theo thể trạng mẫu của từng gói (dòng \"Khẩu phần chuẩn\"). Đăng nhập và nhập chỉ số cơ thể để xem giá theo khẩu phần của bạn.";
    const byDiet = {};
    for (const meal of packages) (byDiet[meal.diet_type] ||= []).push(meal);
    $("#plans").replaceChildren(...Object.values(byDiet).map((plans) => {
      plans.sort((a, b) => a.new_price - b.new_price);
      const first = plans[0];
      return el("article", { className: "plan-row" },
        el("div", { className: "plan-photo ph" }, dishImage(first)),
        el("div", { className: "plan-info" },
          el("h2", { className: "plan-name" }, `Gói ${DIET_LABELS[first.diet_type]}`),
          el("p", { className: "plan-desc" }, (first.description || "").replace(/^3 bữa mỗi ngày trong \d+ ngày\.\s*/, "3 bữa mỗi ngày. ")),
          el("p", { className: "plan-kcal" }, `Khẩu phần chuẩn khoảng ${first.calories} kcal/ngày · ${first.protein_g} g đạm`)),
        el("div", { className: "plan-terms" }, ...plans.map((meal) => {
          const days = Number(meal.name.match(/(\d+) ngày/)[1]);
          return el("div", { className: "plan-term" },
            el("h3", {}, `${days} ngày`),
            ...termPrice(meal, days, quotes.byId.get(meal.id)),
            el("button", { className: "btn btn-leaf btn-sm", onclick: () => choosePlan(meal, days) }, "Chọn"));
        })));
    }));
  } catch (error) {
    $("#plans").replaceChildren(el("div", { className: "text-danger" }, error.message));
  }
}

async function choosePlan(meal, days) {
  selected = { plan_type: meal.diet_type, duration_days: days };
  $("#selectedPlan").textContent = meal.name;
  $("#planBuilder").hidden = false;
  $("#planPreview").replaceChildren();
  $("#previewMsg").textContent = "";
  $("#previewForm").hidden = true;
  $("#planGate").replaceChildren();
  $("#planBuilder").scrollIntoView({ behavior: "smooth" });
  if (document.documentElement.dataset.static) {
    $("#planGate").replaceChildren(el("p", { className: "text-muted mb-0" }, NOT_IN_STATIC));
    return;
  }
  const user = await session;
  if (!user) return goToLogin();
  if (!user.nutrition_targets) {
    $("#planGate").replaceChildren(el("p", { className: "mb-0" }, "Gói ăn được tính theo chỉ số cơ thể của bạn. ",
      el("a", { href: `${BASE}/login` }, "Cập nhật chỉ số trong Tài khoản"), " rồi quay lại chọn gói."));
    return;
  }
  $("#previewForm").hidden = false;
  $("#startDate").focus({ preventScroll: true });
}

const tomorrow = new Date();
tomorrow.setDate(tomorrow.getDate() + 1);
$("#startDate").min = $("#startDate").value = tomorrow.toLocaleDateString("sv"); // ngày theo giờ máy, không theo UTC

const row = (cells, tag = "td") => el("tr", {}, ...cells.map((text, i) => el(tag, { className: i ? "text-end" : "" }, text)));

function renderPlan(plan) {
  const days = plan.days;
  const avg = (key) => days.reduce((sum, day) => sum + Number(day.totals[key] || 0), 0) / (days.length || 1);
  const standardTotal = plan.standard_daily_price * plan.duration_days;
  const different = plan.standard_daily_price !== plan.daily_price;
  const add = el("button", { className: "btn btn-leaf", type: "button", onclick: () => addPlanToCart(plan) }, "Thêm gói vào giỏ");
  $("#planPreview").replaceChildren(
    el("div", { className: "table-responsive" }, el("table", { className: "table table-sm" },
      el("thead", {}, row(["Chỉ số mỗi ngày", "Mục tiêu của bạn", "Thực đơn trung bình"], "th")),
      el("tbody", {}, ...NUTRI_ROWS.map(([key, label, unit]) =>
        row([key === "fiber_g" ? "Xơ (ước tính)" : label, `${fmt(plan.targets[key], 0)} ${unit}`, `${fmt(avg(key))} ${unit}`]))))),
    plan.excluded_allergens && plan.excluded_allergens.length
      ? el("div", { className: "warn mb-2" }, `Đã loại các món có: ${plan.excluded_allergens.join(", ")}.`) : "",
    plan.note ? el("p", { className: "small text-muted" }, plan.note) : "",
    el("div", { className: "insight" },
      el("div", { className: "fw-bold" }, "Giá gói theo khẩu phần của bạn"),
      el("div", {}, el("span", { className: "price" }, `${money(plan.daily_price)}/ngày`), " · ",
        el("b", {}, `Tổng ${money(plan.total_price)}`),
        different ? el("small", { className: "text-muted ms-2" }, `(gói tiêu chuẩn ${money(standardTotal)})`) : null),
      el("div", { className: "small text-muted" }, `${dateVN(plan.start_date)} đến ${dateVN(plan.end_date)} · ${plan.duration_days} ngày`)),
    el("h3", { className: "h6 fw-bold" }, "Thực đơn từng ngày"),
    ...days.map((day, i) => el("details", { className: "plan-day", open: i < 3 },
      el("summary", {}, `${dateVN(day.date)} · ${fmt(day.totals.calories, 0)} kcal`),
      el("div", { className: "table-responsive mt-2" }, el("table", { className: "table table-sm mb-0" },
        el("thead", {}, row(["Bữa", "Món", "Nguyên liệu theo khẩu phần", "Dinh dưỡng"], "th")),
        el("tbody", {}, ...day.slots.map((slot) => el("tr", {},
          el("td", {}, SLOT_NAMES[slot.meal_slot] || slot.meal_slot), el("td", {}, slot.name),
          el("td", { className: "small" }, slot.ingredients && slot.ingredients.length
            ? slot.ingredients.map((g) => `${g.label.split(" (")[0]} ${fmt(g.grams, 0)} g`).join(" · ")
            : `${fmt(slot.portion_scale, 2)} phần`),
          el("td", { className: "text-end small" }, `${fmt(slot.calories, 0)} kcal · Đạm ${fmt(slot.protein_g)} g · Tinh bột ${fmt(slot.carbs_g)} g · Xơ ${fmt(slot.fiber_g)} g (ước tính) · Béo ${fmt(slot.fat_g)} g`)))))))),
    el("div", { className: "mt-3" }, add));
}

function addPlanToCart(plan) {
  const cart = readCart().filter((item) => !(item.type === "subscription" && item.plan_type === plan.plan_type
    && item.duration_days === plan.duration_days && item.start_date === plan.start_date));
  cart.push({
    type: "subscription", key: `sub|${plan.plan_type}|${plan.duration_days}|${plan.start_date}`, plan_type: plan.plan_type,
    duration_days: plan.duration_days, start_date: plan.start_date, end_date: plan.end_date,
    name: `Gói ${DIET_LABELS[plan.plan_type]} ${plan.duration_days} ngày`, price: plan.total_price, quantity: 1,
  });
  saveCart(cart);
  toast("Đã thêm gói vào giỏ");
}

$("#previewForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = $("#previewBtn");
  button.disabled = true;
  button.textContent = "Đang tính…";
  $("#previewMsg").textContent = "";
  $("#planPreview").replaceChildren();
  try {
    renderPlan(await api("/api/subscriptions/preview", { method: "POST", body: { ...selected, start_date: $("#startDate").value } }));
  } catch (error) {
    if (error.status === 401) return goToLogin();
    $("#previewMsg").textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "Xem thực đơn của tôi";
  }
});

loadPlans();
