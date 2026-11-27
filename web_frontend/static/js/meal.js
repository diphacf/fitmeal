// Trang chi tiết món: ảnh, nguyên liệu, tuỳ chọn, thêm vào giỏ, đánh giá và bình luận
const mealId = $("#mealDetail").dataset.mealId;

function option(id, label, values) {
  return el("div", { className: "mb-2" }, el("label", { className: "form-label small mb-1", htmlFor: id }, label),
    el("select", { className: "form-select", id }, ...values.map((value) => el("option", {}, value))));
}

async function loadMeal() {
  try {
    const meal = await api(`/api/meals/${mealId}`);
    const user = await session;
    await loadAllergens();
    document.title = `${meal.name} | FITMEAL`;
    const rows = meal.ingredients || [];
    const note = el("textarea", { className: "form-control", id: "optNote", rows: 2, maxLength: 120, placeholder: "Ví dụ: ít cơm, không hành" });
    const priceBox = el("div", { className: "h4 mb-0" });
    const add = el("button", {
      className: "btn btn-leaf",
      onclick: () => addToCart(meal, [$("#optSauce").value, $("#optSpicy").value, note.value.trim()].filter(Boolean).join(", "), 1, picker.current()),
    });
    const update = () => refreshBuy(meal, user, picker, priceBox, add);
    const picker = portionPicker(meal, user, update);
    update();
    $("#mealDetail").replaceChildren(
      el("div", { className: "col-md-6" }, el("div", { className: "ph rounded overflow-hidden" }, dishImage(meal))),
      el("div", { className: "col-md-6" },
        el("div", { className: "small text-muted" }, `${meal.category} · ${DIET_LABELS[meal.diet_type]}`),
        el("h1", { className: "h2" }, meal.name),
        el("div", { className: "d-flex gap-2 align-items-center mb-2" }, stars(meal.avg_rating), el("span", { className: "kc" }, `${meal.calories} kcal`)),
        el("p", { className: "text-muted" }, meal.description || ""),
        el("p", { className: "small" }, macros(meal)),
        rows.length ? el("table", { className: "table table-sm" },
          el("thead", {}, el("tr", {}, el("th", {}, "Thành phần"), el("th", { className: "text-end" }, "Gam"), el("th", { className: "text-end" }, "Kcal"))),
          el("tbody", {}, ...rows.map(([name, gram, kcal]) =>
            el("tr", {}, el("td", {}, name), el("td", { className: "text-end" }, `${gram} g`), el("td", { className: "text-end" }, String(kcal)))))) : null,
        allergyAlert(meal, user),
        picker.node,
        option("optSauce", "Sốt", ["Sốt chung với cơm", "Sốt riêng (hộp nhỏ)"]),
        option("optSpicy", "Độ cay", ["Không cay", "Cay vừa", "Rất cay"]),
        el("div", { className: "mb-3" }, el("label", { className: "form-label small mb-1", htmlFor: "optNote" }, "Ghi chú"), note),
        el("div", { className: "d-flex align-items-center gap-3" }, priceBox, add)));
  } catch (error) {
    $("#mealDetail").replaceChildren(el("div", { className: "col-12 text-danger" }, error.message));
  }
}

async function loadReviews() {
  const data = await api(`/api/meals/${mealId}/reviews`);
  $("#reviewSummary").replaceChildren(data.avg_rating ? stars(data.avg_rating) : "");
  $("#reviewList").replaceChildren(...(data.reviews.length ? data.reviews.map((review) =>
    el("article", { className: "review border-bottom py-2" },
      el("div", { className: "d-flex gap-2 align-items-center" }, stars(review.rating), el("b", {}, review.author)),
      el("p", { className: "mb-0" }, review.comment)))
    : [el("p", { className: "text-muted" }, "Chưa có đánh giá cho món này.")]));
}

$("#reviewForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await api(`/api/meals/${mealId}/reviews`, { method: "POST", body: { rating: Number($("#rating").value), comment: $("#comment").value } });
    $("#comment").value = "";
    $("#reviewMsg").textContent = "Đã đăng đánh giá của bạn.";
    loadReviews();
  } catch (error) {
    if (error.status === 401) return goToLogin();
    $("#reviewMsg").textContent = error.message;
  }
});

loadMeal();
loadReviews();
