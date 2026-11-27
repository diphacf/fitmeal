// FITMEAL – hàm dùng chung. Dữ liệu từ API luôn đưa vào trang bằng textContent (qua el), không dùng innerHTML.
const BASE = document.documentElement.dataset.base || "";
const AI_MODE = document.documentElement.dataset.aiMode || "tools";
const $ = (selector) => document.querySelector(selector);
// Tiền Việt Nam đồng: dấu chấm phân cách nghìn, không có phần lẻ, ký hiệu ₫ đặt sau số (vd "65.000 ₫")
const VND = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" });
const money = (n) => VND.format(Math.round(Number(n) || 0));
const DIET_LABELS = { chay: "Chay", man: "Mặn", gym: "Gym" };
const STEPS = ["confirmed", "preparing", "cooking", "packed", "delivering", "delivered"];
const STEP_LABELS = ["Xác nhận", "Chuẩn bị nguyên liệu", "Chế biến", "Đóng gói", "Đang giao", "Đã giao"];
// Ngày "2026-10-18" (từ API) hiển thị "18/10/2026"; tách chuỗi để không lệch ngày do múi giờ
const dateVN = (iso) => (iso ? iso.slice(0, 10).split("-").reverse().join("/") : "");
const fmt = (n, digits = 1) => Number(n).toLocaleString("vi-VN", { maximumFractionDigits: digits });
// Chỉ số dinh dưỡng dùng chung: [khóa API, tên, đơn vị]; giới hạn khớp CustomTargets của backend
const NUTRI_ROWS = [["calories", "Calo", "kcal"], ["protein_g", "Đạm", "g"], ["carbs_g", "Tinh bột", "g"], ["fiber_g", "Xơ", "g"], ["fat_g", "Béo", "g"]];
const CUSTOM_BOUNDS = { calories: [200, 1500], protein_g: [0, 150], carbs_g: [0, 250], fiber_g: [0, 40], fat_g: [0, 80] };
const PAYMENT_LABELS = { momo: "QR MoMo", vnpay: "QR VNPay", bank_transfer: "Chuyển khoản", cod: "Tiền mặt khi nhận (COD)" };
const STATUS_LABELS = { pending: "Chờ thanh toán", paid: "Đã thanh toán", cancelled: "Đã hủy" };
const SUB_STATUS_LABELS = { pending: "Chờ thanh toán", active: "Đang chạy", paused: "Tạm dừng", completed: "Đã kết thúc", cancelled: "Đã hủy" };

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "style") node.style.cssText = value;
    else if (key in node && key !== "list") node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

async function api(path, { method = "GET", body } = {}) {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = new Error(typeof data?.detail === "string" ? data.detail : `Máy chủ không phản hồi đúng (mã ${response.status}). Thử lại sau ít phút.`);
    error.status = response.status;
    throw error;
  }
  return data;
}

// Ảnh trong thư mục static cần thêm BASE khi chạy trên GitHub Pages
const asset = (url) => (url && url.startsWith("/") ? BASE + url : url);

function dishImage(meal) {
  const fallback = () => el("span", { className: "ph-label" }, meal.category || "FITMEAL");
  if (!meal.image_url) return fallback();
  const img = el("img", { src: asset(meal.image_url), alt: meal.name, loading: "lazy" });
  img.addEventListener("error", () => img.replaceWith(fallback()));
  return img;
}

// Một ngôi sao SVG vẽ tay + điểm số (vd "4,4"), thay cho chuỗi ký tự ★ trước đây
function starIcon() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 20 20");
  svg.setAttribute("class", "star-icon");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", "M10 1.8l2.5 5.3 5.8.7-4.3 4 1.1 5.7L10 14.7l-5.1 2.8 1.1-5.7-4.3-4 5.8-.7z");
  svg.append(path);
  return svg;
}
function stars(rating) {
  if (!rating) return el("small", { className: "text-muted" }, "Chưa có đánh giá");
  const score = new Intl.NumberFormat("vi-VN", { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(rating);
  return el("span", { className: "rating", role: "img", ariaLabel: `${score} trên 5 sao` }, starIcon(), el("span", {}, score));
}

// Dải ngăn khay thu nhỏ: đạm, tinh bột, béo của món; vạch dưới mỗi ngăn dài theo gam (cùng ngôn ngữ với khay ở trang chủ)
function macroStrip(meal) {
  const parts = [["Đạm", meal.protein_g, "Đạm"], ["Bột", meal.carbs_g, "Tinh bột"], ["Béo", meal.fat_g, "Béo"]];
  return el("div", { className: "macro-strip", role: "img", ariaLabel: parts.map(([, g, full]) => `${full} ${g} g`).join(", ") },
    ...parts.map(([name, grams]) => el("span", {},
      el("b", {}, `${grams} g`), el("small", {}, name),
      el("i", { style: `width:${Math.round((grams / Math.max(...parts.map((p) => p[1]), 1)) * 100)}%` }))));
}

// Đơn vị viết cách số một khoảng trắng (42 g, 451 kcal) theo cách viết đơn vị đo của tiếng Việt
const macros = (meal) => `Đạm ${meal.protein_g} g · Tinh bột ${meal.carbs_g} g · Béo ${meal.fat_g} g`
  + (meal.fiber_g === undefined || meal.fiber_g === null ? "" : ` · Xơ ${fmt(meal.fiber_g)} g (ước tính)`);

function priceTag(meal) {  // chỉ hiện giá bán, không hiện giá gạch
  return el("span", { className: "price text-nowrap" }, money(meal.new_price));
}

/* ---- Dị ứng và khẩu phần tinh chỉnh (dùng ở trang chủ và trang chi tiết món) ---- */
let ALLERGEN_LABELS = {};
let allergenPromise = null;
function loadAllergens() {
  allergenPromise ||= api("/api/nutrition/allergens")
    .then((list) => { ALLERGEN_LABELS = Object.fromEntries(list.map((a) => [a.key, a.label])); return ALLERGEN_LABELS; })
    .catch(() => { allergenPromise = null; return ALLERGEN_LABELS; });
  return allergenPromise;
}

const allergyHits = (meal, user) => (meal.allergens || []).filter((key) => (user?.allergies || []).includes(key)).map((key) => ALLERGEN_LABELS[key] || key);

const allergyAlert = (meal, user) => {
  const hits = allergyHits(meal, user);
  return hits.length ? el("div", { className: "warn mb-2", role: "alert" }, `Món này có ${hits.join(", ")}, thuộc danh sách dị ứng của bạn.`) : null;
};

let pickerCount = 0;
// Chọn khẩu phần: Tiêu chuẩn hoặc Tinh chỉnh. current() trả {} (tiêu chuẩn), null (chưa tính xong) hoặc {custom, price, summary}
function portionPicker(meal, user, onChange) {
  const uid = `pp${++pickerCount}`;
  const daily = user?.nutrition_targets;
  const start = (key) => {
    const [lo, hi] = CUSTOM_BOUNDS[key];
    return Math.min(hi, Math.max(lo, Math.round(Number(daily ? daily[key] / 3 : meal[key]) || 0)));
  };
  let mode = "standard";
  let result = null;
  const resultBox = el("div", { className: "mt-2" });
  const msg = el("div", { className: "small text-danger mt-1", role: "alert" });
  const inputs = {};
  const invalidate = () => { result = null; resultBox.replaceChildren(); onChange(); };
  const grid = el("fieldset", { className: "custom-grid border-0 p-0 m-0" }, ...NUTRI_ROWS.map(([key, label, unit]) => {
    const [lo, hi] = CUSTOM_BOUNDS[key];
    inputs[key] = el("input", { id: `${uid}-${key}`, type: "number", className: "form-control", min: lo, max: hi, step: 1, inputMode: "numeric", value: start(key), oninput: invalidate });
    return el("div", {}, el("label", { className: "form-label small mb-1", htmlFor: `${uid}-${key}` }, `${label} (${unit})`), inputs[key]);
  }));
  const calc = el("button", { type: "button", className: "btn btn-outline-secondary btn-sm mt-2" }, "Tính khẩu phần");
  const customBox = el("div", { hidden: true },
    el("p", { className: "small text-muted mb-2" }, daily ? "Điền sẵn bằng một phần ba nhu cầu mỗi ngày của bạn." : "Điền sẵn bằng chỉ số của món. Sửa lại theo nhu cầu của bạn."),
    grid, calc, msg, resultBox);

  const drawResult = () => {
    const { data, targets } = result;
    resultBox.replaceChildren(
      el("div", { className: "table-responsive" }, el("table", { className: "table table-sm mb-2" },
        el("thead", {}, el("tr", {}, el("th", {}, "Nhóm nguyên liệu"), el("th", { className: "text-end" }, "Chuẩn"), el("th", { className: "text-end" }, "Mới"))),
        el("tbody", {}, ...data.groups.map((g) => el("tr", {}, el("td", {}, g.label), el("td", { className: "text-end" }, `${fmt(g.base_g, 0)} g`), el("td", { className: "text-end" }, `${fmt(g.grams, 0)} g`)))))),
      el("div", { className: "table-responsive" }, el("table", { className: "table table-sm mb-2" },
        el("thead", {}, el("tr", {}, el("th", {}, "Chỉ số"), el("th", { className: "text-end" }, "Bạn nhập"), el("th", { className: "text-end" }, "Đạt được"))),
        el("tbody", {}, ...NUTRI_ROWS.map(([key, label, unit]) => el("tr", {},
          el("td", {}, key === "fiber_g" ? "Xơ (ước tính)" : label), el("td", { className: "text-end" }, `${fmt(targets[key], 0)} ${unit}`),
          el("td", { className: "text-end" }, `${fmt(data.nutrition[key])} ${unit}`)))))),
      ...(data.warnings || []).map((text) => el("div", { className: "warn mb-1", role: "status" }, text)),
      el("div", { className: "mt-2" }, el("span", { className: "fw-bold" }, "Giá khẩu phần này: "), el("span", { className: "price" }, money(data.price)),
        el("small", { className: "text-muted ms-2" }, `Tiêu chuẩn ${money(data.standard_price)}`)));
  };

  calc.addEventListener("click", async () => {
    msg.textContent = "";
    const targets = {};
    for (const [key, label, unit] of NUTRI_ROWS) {
      const [lo, hi] = CUSTOM_BOUNDS[key];
      const value = Number(inputs[key].value);
      if (inputs[key].value === "" || !(value >= lo && value <= hi)) {
        msg.textContent = `${label} cần từ ${fmt(lo, 0)} đến ${fmt(hi, 0)} ${unit}`;
        inputs[key].focus();
        return;
      }
      targets[key] = value;
    }
    calc.disabled = true;
    grid.disabled = true;
    calc.textContent = "Đang tính…";
    try {
      result = { targets, data: await api(`/api/meals/${meal.id}/customize`, { method: "POST", body: targets }) };
      drawResult();
    } catch (error) {
      result = null;
      msg.textContent = error.message;
    } finally {
      calc.disabled = false;
      grid.disabled = false;
      calc.textContent = "Tính khẩu phần";
      onChange();
    }
  });

  const radio = (value, label) => el("label", {}, el("input", {
    type: "radio", name: uid, value, checked: value === "standard",
    onchange: () => { mode = value; customBox.hidden = mode === "standard"; onChange(); },
  }), el("span", {}, label));
  const node = el("fieldset", { className: "mb-2 border-0 p-0" },
    el("legend", { className: "fw-bold fs-6 mb-1 float-none" }, "Khẩu phần"),
    el("div", { className: "seg seg-fill mb-2" }, radio("standard", "Tiêu chuẩn"), radio("custom", "Tinh chỉnh")),
    customBox);
  return {
    node,
    current: () => (mode === "standard" ? {} : result && { custom: result.targets, price: result.data.price, summary: result.data.summary }),
  };
}

// Cập nhật ô giá và nút thêm vào giỏ theo khẩu phần, dị ứng và tồn kho
function refreshBuy(meal, user, picker, priceEl, addBtn) {
  const sel = picker.current();
  const hits = allergyHits(meal, user);
  priceEl.replaceChildren(sel && sel.price
    ? el("span", {}, el("span", { className: "price" }, money(sel.price)), el("small", { className: "text-muted ms-2" }, `Tiêu chuẩn ${money(meal.new_price)}`))
    : priceTag(meal));
  addBtn.disabled = meal.stock <= 0 || hits.length > 0 || sel === null;
  addBtn.textContent = meal.stock <= 0 ? "Hết hàng" : hits.length ? `Không phù hợp: bạn dị ứng ${hits.join(", ")}`
    : sel === null ? "Tính khẩu phần trước" : "Thêm vào giỏ";
}

function tracker(fulfillmentStatus) {
  const step = STEPS.indexOf(fulfillmentStatus);
  return el("div", { className: "tracker mb-2" }, ...STEP_LABELS.map((label, i) =>
    el("div", { className: `st ${i <= step ? "done" : ""}` }, el("div", { className: "dot" }, i <= step ? "✓" : String(i + 1)), label)));
}

function toast(message) {
  $("#toastMsg").textContent = message;
  bootstrap.Toast.getOrCreateInstance($("#toast"), { delay: 2400 }).show();
}

/* ---- Giỏ hàng: chỉ để hiển thị, giá thật do server tính lại khi đặt hàng ---- */
function readCart() {
  try {
    return JSON.parse(localStorage.getItem("fitmeal_cart")) || [];
  } catch {
    return [];
  }
}

function saveCart(cart) {
  try {
    localStorage.setItem("fitmeal_cart", JSON.stringify(cart));
  } catch {
    // Trình duyệt chặn lưu trữ: giỏ hàng chỉ sống trong trang hiện tại
  }
  drawMiniCart(cart);
  document.dispatchEvent(new CustomEvent("cartchange"));
}

function addToCart(meal, options = "", quantity = 1, custom = null) {
  const cart = readCart();
  const tuned = custom && custom.custom ? custom : null; // khẩu phần tinh chỉnh: mỗi bộ chỉ số là một dòng riêng
  const key = `${meal.id}|${options}${tuned ? `|c:${NUTRI_ROWS.map(([k]) => tuned.custom[k]).join("-")}` : ""}`;
  const line = cart.find((item) => item.key === key);
  if (line) line.quantity += quantity;
  else cart.push({ key, id: meal.id, name: meal.name, price: tuned ? tuned.price : meal.new_price, image_url: meal.image_url, options, quantity,
    custom: tuned ? tuned.custom : undefined, summary: tuned ? tuned.summary : undefined });
  saveCart(cart);
  toast(`Đã thêm “${meal.name}” vào giỏ`);
}

function changeCartLine(key, delta) {
  const cart = readCart().map((item) => (item.key === key ? { ...item, quantity: item.quantity + delta } : item));
  saveCart(cart.filter((item) => item.quantity > 0));
}

function cartLine(item) {
  if (item.type === "subscription") {
    return el("div", { className: "border-bottom py-2" },
      el("div", { className: "d-flex justify-content-between gap-2" }, el("b", {}, item.name), el("span", {}, money(item.price))),
      el("div", { className: "small text-muted" }, `${dateVN(item.start_date)} đến ${dateVN(item.end_date)} · ${item.duration_days} ngày`),
      el("div", { className: "d-flex mt-1" },
        el("button", { type: "button", className: "btn btn-sm btn-link text-danger ms-auto", ariaLabel: `Xóa ${item.name} khỏi giỏ`, onclick: () => changeCartLine(item.key, -item.quantity) }, "Xóa")));
  }
  return el("div", { className: "border-bottom py-2" },
    el("div", { className: "d-flex justify-content-between gap-2" }, el("b", {}, item.name), el("span", {}, money(item.price * item.quantity))),
    item.options ? el("div", { className: "small text-muted" }, item.options) : null,
    item.summary ? el("div", { className: "small text-muted" }, item.summary) : null,
    el("div", { className: "d-flex align-items-center gap-2 mt-1" },
      el("div", { className: "qty", role: "group", ariaLabel: `Số lượng ${item.name}` },
        el("button", { type: "button", ariaLabel: `Giảm ${item.name}`, onclick: () => changeCartLine(item.key, -1) }, "−"),
        el("span", {}, String(item.quantity)),
        el("button", { type: "button", ariaLabel: `Tăng ${item.name}`, onclick: () => changeCartLine(item.key, 1) }, "+")),
      el("button", { type: "button", className: "btn btn-sm btn-link text-danger ms-auto", ariaLabel: `Xóa ${item.name} khỏi giỏ`, onclick: () => changeCartLine(item.key, -item.quantity) }, "Xóa")));
}

function drawMiniCart(cart = readCart()) {
  $("#cartCount").textContent = cart.reduce((sum, item) => sum + item.quantity, 0);
  $("#cartTotal").textContent = money(cart.reduce((sum, item) => sum + item.price * item.quantity, 0));
  $("#cartList").replaceChildren(...(cart.length ? cart.map(cartLine)
    : [el("p", { className: "text-muted" }, "Giỏ hàng trống. Thêm món từ Thực đơn.")]));
}

function showPayment(target, result) {
  target.replaceChildren(el("h3", { className: "h5 fw-bold" }, `Đã tạo đơn #${result.order_id}, tổng ${money(result.total_price)}`));
  if (result.qr_url) {
    target.append(el("img", { src: result.qr_url, alt: "Mã QR thanh toán", className: "qr my-2" }),
      el("p", {}, "Quét mã để thanh toán (mô phỏng, không thu tiền thật)."));
  } else if (result.transfer_info) {
    const info = result.transfer_info;
    target.append(el("p", { className: "mb-1" }, `${info.bank}, STK ${info.account_no}, chủ tài khoản ${info.account_name}.`),
      el("p", {}, "Nội dung chuyển khoản: ", el("b", {}, info.content)));
  } else {
    target.append(el("p", {}, "Bạn thanh toán tiền mặt khi nhận hàng."));
  }
  target.append(el("p", { className: "small text-muted mb-2" }, "FITMEAL không bao giờ yêu cầu chuyển khoản qua shipper."),
    el("a", { className: "btn btn-outline-secondary btn-sm", href: `${BASE}/login` }, "Theo dõi đơn trong Tài khoản"));
  target.hidden = false;
  target.scrollIntoView({ behavior: "smooth", block: "start" });
}

function goToLogin() {
  location.href = `${BASE}/login?next=${encodeURIComponent(location.pathname)}`;
}

async function loadSession() {
  if (document.documentElement.dataset.static) return null;
  try {
    const user = await api("/api/auth/me");
    $("#navAccount").textContent = "Tài khoản";
    $("#navAdmin").classList.toggle("d-none", user.role !== "admin");
    return user;
  } catch {
    return null;
  }
}

const session = loadSession();
drawMiniCart();
for (const link of document.querySelectorAll("#mainNav .nav-link")) {
  if (link.pathname === location.pathname && !link.hash) link.classList.add("active");
}
