// Đăng nhập, đăng ký, trang tài khoản: gói ăn (Đổi món, Gia hạn), đơn hàng 6 bước, hủy đơn chờ thanh toán
const SLOT_LABELS = { sang: "Sáng", trua: "Trưa", toi: "Tối" };

function afterLogin() {
  const next = new URLSearchParams(location.search).get("next") || "";
  // Chỉ quay về đường dẫn trong site, chặn open redirect
  location.href = next.startsWith("/") && !next.startsWith("//") ? next : `${BASE}/`;
}

$("#loginForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await api("/api/auth/login", { method: "POST", body: { email: $("#loginEmail").value, password: $("#loginPassword").value } });
    afterLogin();
  } catch (error) {
    $("#loginMsg").textContent = error.message;
  }
});

const SEX_LABELS = { male: "Nam", female: "Nữ" };
const ACTIVITY_LABELS = {
  sedentary: "Ít vận động (văn phòng)", light: "Nhẹ (1–3 buổi/tuần)", moderate: "Vừa (3–5 buổi/tuần)",
  active: "Nhiều (6–7 buổi/tuần)", very_active: "Rất nhiều (lao động nặng, tập 2 lần/ngày)",
};
const GOAL_LABELS = { bulking: "Tăng cơ (Bulking)", cutting: "Giảm mỡ (Cutting)", keep_fit: "Giữ dáng (Keep Fit)" };
// [min, max, đơn vị, số nguyên?, nhãn]
const BODY_RANGES = { height_cm: [120, 220, "cm", true, "Chiều cao"], weight_kg: [30, 250, "kg", false, "Cân nặng"], age: [14, 90, "tuổi", true, "Tuổi"] };

const targetStats = (t) => el("dl", { className: "stat-grid mb-0" }, ...NUTRI_ROWS.map(([key, label, unit]) =>
  el("div", {}, el("dt", {}, label), el("dd", {}, `${fmt(t[key], 0)} ${unit}`))));

function radioSeg(prefix, name, legend, labels, checked, extra = "") {
  return el("fieldset", { className: "mb-2 border-0 p-0" },
    el("legend", { className: "form-label small mb-1 float-none" }, legend),
    el("div", { className: `seg ${extra}` }, ...Object.entries(labels).map(([value, label]) =>
      el("label", {}, el("input", { type: "radio", name: `${prefix}${name}`, value, checked: value === checked, required: true }), el("span", {}, label)))));
}

// Các ô chỉ số cơ thể + bảng nhu cầu mỗi ngày tính trực tiếp (gọi API sau 300 ms ngừng gõ)
function profileFields(prefix, v = {}) {
  const inputs = {};
  const numbers = Object.entries(BODY_RANGES).map(([name, [lo, hi, unit, whole, label]]) => {
    inputs[name] = el("input", { id: `${prefix}${name}`, type: "number", className: "form-control", min: lo, max: hi, step: whole ? 1 : 0.1,
      inputMode: "decimal", required: true, value: v[name] ?? "" });
    return el("div", { className: "col-4" }, el("label", { className: "form-label small mb-1", htmlFor: `${prefix}${name}` }, name === "age" ? label : `${label} (${unit})`), inputs[name]);
  });
  const activity = el("select", { id: `${prefix}activity`, className: "form-select", required: true },
    el("option", { value: "" }, "Chọn mức vận động"), ...Object.entries(ACTIVITY_LABELS).map(([value, label]) => el("option", { value }, label)));
  activity.value = v.activity_level || "";
  const panel = el("div", { className: "insight mb-0", hidden: true, "aria-live": "polite" });
  const node = el("div", {},
    el("div", { className: "row g-2 mb-2" }, ...numbers),
    radioSeg(prefix, "sex", "Giới tính", SEX_LABELS, v.sex),
    el("div", { className: "mb-2" }, el("label", { className: "form-label small mb-1", htmlFor: `${prefix}activity` }, "Mức vận động"), activity),
    radioSeg(prefix, "goal", "Mục tiêu", GOAL_LABELS, v.goal, "seg-fill"),
    panel);

  const read = () => {
    const body = {
      sex: node.querySelector(`input[name="${prefix}sex"]:checked`)?.value, activity_level: activity.value,
      goal: node.querySelector(`input[name="${prefix}goal"]:checked`)?.value,
    };
    if (!body.sex || !body.activity_level || !body.goal) return null;
    for (const [name, [lo, hi, , whole]] of Object.entries(BODY_RANGES)) {
      const n = Number(inputs[name].value);
      if (inputs[name].value === "" || !(n >= lo && n <= hi) || (whole && !Number.isInteger(n))) return null;
      body[name] = n;
    }
    return body;
  };
  let timer;
  let seq = 0;
  const update = () => {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const body = read();
      const mine = ++seq;
      if (!body) { panel.hidden = true; return; }
      try {
        const t = await api("/api/nutrition/targets", { method: "POST", body });
        if (mine !== seq) return;
        panel.replaceChildren(el("h3", { className: "h6 fw-bold mb-2" }, "Nhu cầu mỗi ngày của bạn"), targetStats(t));
        panel.hidden = false;
      } catch {
        if (mine === seq) panel.hidden = true;
      }
    }, 300);
  };
  node.addEventListener("input", update);
  node.addEventListener("change", update);
  if (read()) update();
  const invalidMessage = "Điền đủ chỉ số cơ thể: chiều cao 120–220 cm, cân nặng 30–250 kg, tuổi 14–90, rồi chọn giới tính, mức vận động và mục tiêu.";
  return { node, read, invalidMessage };
}

// Chip dị ứng: danh sách lấy từ API
function allergyChips(selected = []) {
  const box = el("div", { className: "d-flex flex-wrap gap-2" }, el("span", { className: "small text-muted" }, "Đang tải danh sách…"));
  loadAllergens().then((map) => {
    const entries = Object.entries(map);
    box.replaceChildren(...(entries.length ? entries.map(([key, label]) =>
      el("label", { className: "chip-check" }, el("input", { type: "checkbox", value: key, checked: selected.includes(key) }), el("span", {}, label)))
      : [el("span", { className: "small text-danger" }, "Không tải được danh sách dị ứng. Tải lại trang để thử lại.")]));
  });
  return {
    node: el("div", {}, el("p", { className: "small text-muted mb-2" }, "Bỏ trống nếu không dị ứng"), box),
    read: () => [...box.querySelectorAll("input:checked")].map((input) => input.value),
  };
}

const regProfile = profileFields("reg-");
const regAllergy = allergyChips();
$("#regProfile").append(regProfile.node);
$("#regAllergy").append(regAllergy.node);

$("#registerForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const profile = regProfile.read();
  if (!profile) { $("#registerMsg").textContent = regProfile.invalidMessage; return; }
  const button = $("#registerBtn");
  button.disabled = true;
  button.textContent = "Đang tạo tài khoản…";
  $("#registerMsg").textContent = "";
  try {
    await api("/api/auth/register", {
      method: "POST",
      body: {
        full_name: $("#regName").value, email: $("#regEmail").value, password: $("#regPassword").value,
        phone: $("#regPhone").value || null, address: $("#regAddress").value || null, privacy_consent: $("#regConsent").checked,
        ...profile, allergies: regAllergy.read(),
      },
    });
    afterLogin();
  } catch (error) {
    $("#registerMsg").textContent = error.message;
    button.disabled = false;
    button.textContent = "Tạo tài khoản";
  }
});

function field(label, control) {
  return el("div", { className: "col-sm-6 col-lg-3" }, el("label", { className: "form-label small mb-1" }, label, control));
}

function swapForm(sub, choices, user) {
  const day = el("input", { type: "date", className: "form-control", required: true,
    min: new Date().toLocaleDateString("sv"), max: sub.end_date });
  const slot = el("select", { className: "form-select" }, ...Object.entries(SLOT_LABELS).map(([value, label]) => el("option", { value }, label)));
  const meal = el("select", { className: "form-select" },
    ...choices.map((m) => {
      const hits = allergyHits(m, user);
      return el("option", { value: m.id, disabled: m.stock <= 0 || hits.length > 0 }, `${m.name} (${m.calories} kcal)${m.stock <= 0 ? " – hết" : ""}${hits.length ? ` – có ${hits.join(", ")}` : ""}`);
    }));
  const message = el("div", { className: "small mt-1", role: "status" });
  const form = el("form", { className: "row g-2 align-items-end mt-2" },
    field("Ngày", day), field("Bữa", slot), field("Món mới", meal),
    el("div", { className: "col-sm-6 col-lg-3" }, el("button", { className: "btn btn-leaf w-100", type: "submit" }, "Xác nhận đổi món")),
    el("div", { className: "col-12" }, message));
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const result = await api(`/api/subscriptions/${sub.id}/menu`, {
        method: "PATCH", body: { date: day.value, meal_slot: slot.value, new_meal_id: Number(meal.value) },
      });
      toast(`Đã đổi bữa ${SLOT_LABELS[result.meal_slot].toLowerCase()} ngày ${dateVN(result.date)} sang ${result.meal_name}`);
      drawSubscriptions(user);
    } catch (error) {
      message.textContent = error.message;
    }
  });
  return form;
}

function renewForm(sub) {
  const duration = el("select", { className: "form-select" }, ...[7, 14, 30].map((d) => el("option", { value: d }, `${d} ngày`)));
  const payment = el("select", { className: "form-select" },
    el("option", { value: "momo" }, "QR MoMo"), el("option", { value: "vnpay" }, "QR VNPay"), el("option", { value: "bank_transfer" }, "Chuyển khoản"));
  const result = el("div", { className: "mt-2", hidden: true });
  const message = el("div", { className: "small text-danger mt-1", role: "alert" });
  const form = el("form", { className: "row g-2 align-items-end mt-2" },
    field("Gia hạn thêm", duration), field("Thanh toán", payment),
    el("div", { className: "col-sm-6 col-lg-3" }, el("button", { className: "btn btn-outline-secondary w-100", type: "submit" }, "Gia hạn")),
    el("div", { className: "col-12" }, message, result));
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const data = await api(`/api/subscriptions/${sub.id}/renew`, {
        method: "POST", body: { duration_days: Number(duration.value), payment_method: payment.value },
      });
      toast(`Đã tạo gói gia hạn từ ${dateVN(data.start_date)} đến ${dateVN(data.end_date)}. Thanh toán xong bạn được cộng ${data.bonus_points} điểm.`);
      showPayment(result, data);
    } catch (error) {
      message.textContent = error.message;
    }
  });
  return form;
}

async function drawSubscriptions(user) {
  await loadAllergens();
  const subs = await api("/api/subscriptions");
  if (!subs.length) {
    $("#mySubscriptions").replaceChildren(el("p", { className: "text-muted" }, "Bạn chưa đăng ký gói nào. ",
      el("a", { href: `${BASE}/subscription` }, "Xem gói định kỳ")));
    return;
  }
  const cards = await Promise.all(subs.slice(0, 5).map(async (sub) => {
    const card = el("div", { className: "card p-3 mb-2" },
      el("div", { className: "d-flex justify-content-between flex-wrap gap-2" },
        el("b", {}, `Gói ${DIET_LABELS[sub.plan_type]} ${sub.duration_days} ngày`),
        el("span", { className: "badge text-bg-light" }, SUB_STATUS_LABELS[sub.status] || sub.status)),
      el("div", { className: "small text-muted" },
        `${dateVN(sub.start_date)} đến ${dateVN(sub.end_date)} · giao ${(sub.delivery_time_slot || "").replace("-", "–")} · ${money(sub.total_price)}`));
    if (["pending", "active"].includes(sub.status)) {
      const [choices, changes] = await Promise.all([
        api(`/api/meals?meal_type=retail&diet_type=${sub.plan_type}&size=60`),
        api(`/api/subscriptions/${sub.id}/menu`),
      ]);
      if (changes.length) {
        card.append(el("ul", { className: "small mb-0 mt-2" }, ...changes.map((c) =>
          el("li", {}, `${dateVN(c.date)} · bữa ${SLOT_LABELS[c.meal_slot].toLowerCase()}: ${c.meal_name}${c.portion_scale ? ` · ${fmt(c.portion_scale, 2)} phần` : ""}`))));
      }
      card.append(swapForm(sub, choices, user));
    }
    if (["active", "completed"].includes(sub.status) && !subs.some((other) => other.renewed_from_id === sub.id && other.status !== "cancelled")) {
      card.append(renewForm(sub));
    }
    return card;
  }));
  $("#mySubscriptions").replaceChildren(...cards);
}

function orderCard(order) {
  const details = el("div", { className: "small mt-2", hidden: true },
    el("ul", { className: "mb-1" }, ...order.items.map((item) =>
      el("li", {}, `${item.name || "Món"} × ${item.quantity}`, item.options ? el("span", { className: "text-muted" }, ` (${item.options})`) : null))),
    el("div", {}, `Giao ${order.delivery_time_slot || ""} tới ${order.delivery_address || ""}`));
  const cancel = order.status === "pending" ? el("button", {
    className: "btn btn-sm btn-outline-danger",
    onclick: async () => {
      if (!confirm(`Hủy đơn #${order.id}?`)) return;
      try {
        await api(`/api/orders/${order.id}/cancel`, { method: "POST" });
        toast(`Đã hủy đơn #${order.id}`);
        drawOrders();
      } catch (error) {
        toast(error.message);
      }
    },
  }, "Hủy đơn") : null;
  return el("div", { className: "card p-3 mb-2" },
    el("div", { className: "d-flex justify-content-between mb-2 flex-wrap gap-2" },
      el("b", {}, `Đơn #${order.id} · ${new Date(order.created_at).toLocaleDateString("vi-VN")}`),
      el("span", {}, el("span", { className: "badge text-bg-light me-2" }, STATUS_LABELS[order.status]), el("span", { className: "price" }, money(order.total_price)))),
    order.status === "cancelled" ? null : tracker(order.fulfillment_status),
    el("div", { className: "d-flex gap-2" },
      el("button", { className: "btn btn-sm btn-outline-secondary", onclick: () => { details.hidden = !details.hidden; } }, "Chi tiết đơn"),
      order.status === "pending" && ["momo", "vnpay"].includes(order.payment_method)
        ? el("a", { className: "btn btn-sm btn-outline-secondary", href: `${BASE}/api/payments/${order.id}/qr.png`, target: "_blank" }, "Mã QR") : null,
      cancel),
    details);
}

async function drawOrders() {
  const orders = await api("/api/orders");
  $("#myOrders").replaceChildren(...(orders.length ? orders.map(orderCard)
    : [el("p", { className: "text-muted" }, "Bạn chưa có đơn nào. Chọn một món ở Thực đơn.")]));
}

async function showAccount(user) {
  $("#guestView").hidden = true;
  $("#accountView").hidden = false;
  $("#accountName").textContent = user.full_name;
  $("#accountInfo").textContent = `${user.email} · ${user.loyalty_points} điểm tích lũy`;
  drawProfile(user);
  await Promise.all([drawSubscriptions(user), drawOrders()]);
}

// Thẻ "Chỉ số và nhu cầu dinh dưỡng": xem và sửa hồ sơ
function drawProfile(user) {
  const targets = user.nutrition_targets;
  $("#profileForm").hidden = true;
  $("#profileView").hidden = false;
  $("#editProfile").hidden = false;
  $("#editProfile").textContent = targets ? "Sửa chỉ số" : "Nhập chỉ số";
  $("#editProfile").onclick = () => openProfileForm(user, Boolean(targets));
  if (!targets) {
    $("#profileView").replaceChildren(el("div", { className: "insight mb-0" },
      "Bạn chưa nhập chỉ số cơ thể. Nhập chỉ số để đặt gói định kỳ theo nhu cầu và tinh chỉnh khẩu phần món lẻ."));
    openProfileForm(user, false);
    return;
  }
  $("#profileView").replaceChildren(
    el("p", { className: "small mb-2" }, `${user.height_cm} cm · ${fmt(user.weight_kg)} kg · ${user.age} tuổi · ${SEX_LABELS[user.sex]} · ${ACTIVITY_LABELS[user.activity_level]} · ${GOAL_LABELS[user.goal]}`),
    el("div", { className: "fw-bold small mb-1" }, "Nhu cầu mỗi ngày"),
    targetStats(targets),
    el("p", { className: "small text-muted mt-2 mb-1" }, `BMR ${fmt(targets.bmr, 0)} kcal · TDEE ${fmt(targets.tdee, 0)} kcal (công thức Mifflin–St Jeor)`),
    el("p", { className: "small mb-0" }, `Dị ứng: ${(user.allergy_labels || []).join(", ") || "không"}`));
}

function openProfileForm(user, canCancel) {
  const fields = profileFields("pf-", user);
  const allergies = allergyChips(user.allergies || []);
  const message = el("div", { className: "small text-danger mt-2", role: "alert" });
  const save = el("button", { className: "btn btn-leaf", type: "submit" }, "Lưu chỉ số");
  const form = $("#profileForm");
  form.replaceChildren(
    el("fieldset", { className: "step" }, el("legend", {}, "Chỉ số cơ thể"), fields.node),
    el("fieldset", { className: "step" }, el("legend", {}, "Dị ứng thực phẩm"), allergies.node),
    el("div", { className: "d-flex gap-2" }, save,
      canCancel ? el("button", { className: "btn btn-outline-secondary", type: "button", onclick: () => drawProfile(user) }, "Hủy") : null),
    message);
  form.onsubmit = async (event) => {
    event.preventDefault();
    const body = fields.read();
    if (!body) { message.textContent = fields.invalidMessage; return; }
    save.disabled = true;
    save.textContent = "Đang lưu…";
    message.textContent = "";
    try {
      const updated = await api("/api/auth/me/profile", { method: "PUT", body: { ...body, allergies: allergies.read() } });
      toast("Đã lưu chỉ số cơ thể");
      drawProfile(updated);
      drawSubscriptions(updated);
    } catch (error) {
      message.textContent = error.message;
      save.disabled = false;
      save.textContent = "Lưu chỉ số";
    }
  };
  form.hidden = false;
  $("#profileView").hidden = canCancel ? true : false;
  $("#editProfile").hidden = true;
}

$("#logout").addEventListener("click", async () => {
  await api("/api/auth/logout", { method: "POST" });
  location.href = `${BASE}/`;
});

$("#deleteAccount").addEventListener("click", async () => {
  if (!confirm("Xóa tài khoản? Dữ liệu cá nhân sẽ được ẩn danh và không khôi phục được.")) return;
  await api("/api/auth/me", { method: "DELETE" });
  location.href = `${BASE}/`;
});

session.then((user) => { if (user) showAccount(user); });
