// Trang chủ: tìm kiếm, lọc chế độ ăn/loại/calo, sắp xếp, skeleton, chi tiết món, thêm vào giỏ
let meals = [];
let current = null;
let me = null;
let picker = null;

// Đọc bộ lọc thẳng từ form: không giữ state riêng, HTML là nguồn duy nhất của các lựa chọn
function readFilters() {
  const [minCal, maxCal] = ($("#fKcal").value || "-").split("-");
  return {
    diet: $("#fDiet input:checked").value, category: $("#fType").value, minCal, maxCal,
    q: $("#search").value.trim(), sort: $("#sort").value,
  };
}

function skeleton() {
  const card = () => el("div", { className: "col-6 col-md-4 col-lg-3 col-xxl-2" }, el("div", { className: "dish" },
    el("div", { className: "ph sk" }),
    el("div", { className: "p-3" }, el("div", { className: "sk mb-2", style: "height:16px;width:80%" }),
      el("div", { className: "sk", style: "height:12px;width:50%" }))));
  $("#grid").replaceChildren(...Array.from({ length: 8 }, card));
}

function dishCard(meal) {
  const open = () => openDish(meal);
  return el("div", { className: "col-6 col-md-4 col-lg-3 col-xxl-2" },
    el("div", {
      className: "dish", tabIndex: 0, role: "button", ariaLabel: `Xem ${meal.name}`, onclick: open,
      onkeydown: (event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); open(); } },
    },
      el("div", { className: "ph" }, dishImage(meal), meal.stock <= 0 ? el("span", { className: "soldout" }, "Hết hàng") : null,
        allergyHits(meal, me).length ? el("span", { className: "allergy-badge" }, `Có ${allergyHits(meal, me).join(", ")}`) : null),
      el("div", { className: "dish-body" },
        el("h3", { className: "dish-name" }, meal.name),
        el("div", { className: "dish-meta" }, el("span", { className: "kc" }, `${meal.calories} kcal`),
          `${meal.category} · ${DIET_LABELS[meal.diet_type]}`),
        macroStrip(meal),
        el("div", { className: "dish-foot" }, priceTag(meal), stars(meal.avg_rating)))));
}

async function refresh() {
  const f = readFilters();
  $("#fReset").hidden = !(f.diet || f.category || f.minCal || f.maxCal || f.q || f.sort);
  skeleton();
  const params = new URLSearchParams({ meal_type: "retail", size: 60 });
  if (f.diet) params.set("diet_type", f.diet);
  if (f.category) params.set("category", f.category);
  if (f.minCal) params.set("min_cal", f.minCal);
  if (f.maxCal) params.set("max_cal", f.maxCal);
  if (f.q) params.set("q", f.q);
  if (f.sort) params.set("sort_by", f.sort);
  try {
    meals = await api(`/api/meals?${params}`);
    me = await session;
    await loadAllergens();
    $("#resultInfo").textContent = `${meals.length} món phù hợp`;
    $("#grid").replaceChildren(...(meals.length ? meals.map(dishCard)
      : [el("div", { className: "col-12 text-center text-muted py-5" }, "Chưa có món phù hợp. Thử bỏ bớt bộ lọc.")]));
  } catch (error) {
    $("#resultInfo").textContent = "";
    $("#grid").replaceChildren(el("div", { className: "col-12 text-danger" }, error.message));
  }
}

function openDish(meal) {
  current = meal;
  $("#dmTitle").textContent = meal.name;
  $("#dmImg").replaceChildren(dishImage(meal));
  $("#dmMeta").replaceChildren(stars(meal.avg_rating), el("span", { className: "kc" }, `${meal.calories} kcal`),
    el("span", { className: "badge text-bg-light" }, DIET_LABELS[meal.diet_type]));
  $("#dmDesc").textContent = meal.description || "";
  $("#dmMacros").textContent = macros(meal);
  $("#dmLink").href = `${BASE}/meals/${meal.id}`;
  const rows = meal.ingredients || [];
  $("#dmIng").replaceChildren(...rows.map(([name, gram, kcal]) =>
    el("tr", {}, el("td", {}, name), el("td", { className: "text-end" }, `${gram} g`), el("td", { className: "text-end" }, String(kcal)))),
    el("tr", { className: "fw-bold" }, el("td", {}, "Tổng"),
      el("td", { className: "text-end" }, `${rows.reduce((sum, row) => sum + row[1], 0)} g`),
      el("td", { className: "text-end" }, String(meal.calories))));
  $("#optSauce").selectedIndex = 0;
  $("#optSpicy").selectedIndex = 0;
  $("#optNote").value = "";
  const alert = allergyAlert(meal, me);
  $("#dmAlert").replaceChildren(...(alert ? [alert] : []));
  const update = () => refreshBuy(meal, me, picker, $("#dmPrice"), $("#dmAdd"));
  picker = portionPicker(meal, me, update);
  $("#dmPortion").replaceChildren(picker.node);
  update();
  bootstrap.Modal.getOrCreateInstance($("#dishModal")).show();
}

$("#dmAdd").addEventListener("click", () => {
  const note = $("#optNote").value.trim();
  addToCart(current, [$("#optSauce").value, $("#optSpicy").value, note].filter(Boolean).join(", "), 1, picker.current());
  bootstrap.Modal.getInstance($("#dishModal")).hide();
});

let searchTimer;
$("#filters").addEventListener("submit", (event) => event.preventDefault());
$("#filters").addEventListener("change", (event) => { if (event.target.id !== "search") refresh(); });
$("#filters").addEventListener("reset", () => setTimeout(refresh)); // chờ form trả về giá trị mặc định rồi mới tải lại
$("#search").addEventListener("input", () => { clearTimeout(searchTimer); searchTimer = setTimeout(refresh, 300); });

refresh();

// Khay ví dụ ở đầu trang: bữa trưa (40% ngày) của nam 70 kg, 175 cm, 25 tuổi, làm văn phòng.
// Số tính bằng đúng công thức của backend/services/nutrition.py; đổi mục tiêu thì các ngăn co giãn theo gam.
const TRAY_EXAMPLE = {
  cutting: { kcal: 644, protein: 62, carbs: 59, fiber: 10, fat: 18 },
  keep_fit: { kcal: 804, protein: 45, carbs: 96, fiber: 11, fat: 27 },
  bulking: { kcal: 924, protein: 56, carbs: 118, fiber: 13, fat: 26 },
};
const REDUCED_MOTION = matchMedia("(prefers-reduced-motion: reduce)").matches;
// Số gam đếm dần từ giá trị cũ tới giá trị mới trong lúc ngăn co giãn (0,6 giây, chậm dần về cuối)
function countTo(node, to, prefix) {
  const from = Number(node.dataset.value || to);
  node.dataset.value = to;
  if (REDUCED_MOTION || from === to) { node.textContent = `${prefix}${to} g`; return; }
  const start = performance.now();
  const step = (now) => {
    const t = Math.min(1, (now - start) / 600);
    node.textContent = `${prefix}${Math.round(from + (to - from) * (1 - (1 - t) ** 3))} g`;
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
function drawTray(goal) {
  const values = TRAY_EXAMPLE[goal];
  document.querySelectorAll("#tray .well").forEach((well) => {
    const key = well.dataset.key;
    const grams = values[key];
    well.style.flexGrow = String(key === "fiber" ? grams * 4 : grams); // xơ ít gam nhưng là cả ngăn rau
    countTo(well.querySelector("[data-num]"), grams, key === "fiber" ? "≈" : "");
  });
  $("#trayKcal").textContent = `${values.kcal} kcal`;
}
document.querySelectorAll("input[name=heroGoal]").forEach((input) =>
  input.addEventListener("change", () => drawTray(input.value)));
drawTray("keep_fit");

// Khách đã có hồ sơ: nút chính dẫn tới gói tính theo khẩu phần của họ thay vì mời đăng ký
session.then((user) => {
  if (!user?.nutrition_targets) return;
  $("#heroCta").textContent = `Đặt gói theo ${new Intl.NumberFormat("vi-VN").format(user.nutrition_targets.calories)} kcal của bạn`;
  $("#heroCta").href = `${BASE}/subscription`;
});
