// Trang giỏ hàng: sửa số lượng, mã giảm giá, khung giờ giao, thanh toán QR / chuyển khoản / COD
function renderCartPage() {
  const cart = readCart();
  $("#subtotal").textContent = money(cart.reduce((sum, item) => sum + item.price * item.quantity, 0));
  $("#cartPage").replaceChildren(...(cart.length ? cart.map(cartLine)
    : [el("p", { className: "mb-0" }, "Giỏ hàng đang trống. ", el("a", { href: `${BASE}/#menu` }, "Xem thực đơn"))]));
}

// Mỗi lần đặt hàng: món lẻ gửi một đơn, mỗi gói định kỳ gửi một đăng ký riêng; dòng nào thành công thì xóa khỏi giỏ
function resultSection(title) {
  const box = el("div", { className: "mb-3" }, el("h2", { className: "h5 fw-bold" }, title));
  const body = el("div");
  box.append(body);
  $("#paymentResult").append(box);
  return body;
}

$("#checkoutForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const cart = readCart();
  if (!cart.length) {
    $("#checkoutMsg").textContent = "Giỏ hàng đang trống";
    return;
  }
  const button = event.target.querySelector("button[type=submit]");
  button.disabled = true;
  button.textContent = "Đang đặt hàng…";
  $("#checkoutMsg").textContent = "";
  const retail = cart.filter((item) => item.type !== "subscription");
  const subs = cart.filter((item) => item.type === "subscription");
  const done = new Set();
  const errors = [];
  let unauthorized = false;
  const fail = (error, label) => {
    if (error.status === 401) unauthorized = true;
    errors.push(`${label}: ${error.message}`);
  };
  if (retail.length) {
    try {
      const result = await api("/api/orders", {
        method: "POST",
        body: {
          items: retail.map((item) => ({ meal_id: item.id, quantity: item.quantity, options: item.options || null, ...(item.custom ? { custom: item.custom } : {}) })),
          payment_method: $("#payment").value, delivery_address: $("#address").value,
          delivery_time_slot: $("#slot").value, coupon_code: $("#coupon").value.trim() || null,
        },
      });
      retail.forEach((item) => done.add(item.key));
      $("#paymentResult").hidden = false;
      showPayment(resultSection("Đơn món lẻ"), result);
    } catch (error) {
      fail(error, "Đơn món lẻ");
    }
  }
  for (const item of subs) {
    try {
      const result = await api("/api/subscriptions", {
        method: "POST",
        body: {
          plan_type: item.plan_type, duration_days: item.duration_days, start_date: item.start_date,
          delivery_time_slot: $("#slot").value, delivery_address: $("#address").value, payment_method: $("#payment").value,
        },
      });
      done.add(item.key);
      $("#paymentResult").hidden = false;
      showPayment(resultSection(`Gói định kỳ: ${item.name}`), result);
    } catch (error) {
      fail(error, item.name);
    }
  }
  if (done.size) saveCart(readCart().filter((item) => !done.has(item.key)));
  button.disabled = false;
  button.textContent = "Đặt hàng";
  if (unauthorized && !done.size) return goToLogin();
  if (errors.length) {
    $("#checkoutMsg").replaceChildren(...errors.map((text) => el("div", {}, text)));
    return;
  }
  event.target.hidden = true; // ẩn form để không bấm Đặt hàng lần hai
});

document.addEventListener("cartchange", renderCartPage);
session.then((user) => { if (user && !$("#address").value) $("#address").value = user.address || ""; });
renderCartPage();
