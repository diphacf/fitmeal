// Chỉ nạp trong bản GitHub Pages (không có backend): trả lời các API đọc thực đơn từ file JSON tĩnh.
{
  const catalog = fetch(`${BASE}/static/data/catalog.json`).then((response) => response.json());
  const sorters = {
    price_asc: (a, b) => a.new_price - b.new_price,
    price_desc: (a, b) => b.new_price - a.new_price,
    protein_desc: (a, b) => b.protein_g - a.protein_g,
    calories_asc: (a, b) => a.calories - b.calories,
    rating_desc: (a, b) => (b.avg_rating || 0) - (a.avg_rating || 0),
    best_selling: (a, b) => (b.sold || 0) - (a.sold || 0),
  };

  window.api = async (path) => {
    const url = new URL(path, location.origin);
    const params = url.searchParams;
    const { meals, reviews, allergens } = await catalog;
    if (url.pathname === "/api/nutrition/allergens") return allergens || [];
    const detail = url.pathname.match(/^\/api\/meals\/(\d+)(\/reviews)?$/);
    if (detail && detail[2]) return reviews[detail[1]] || { avg_rating: null, reviews: [] };
    if (detail) return meals.find((meal) => meal.id === Number(detail[1]));
    if (url.pathname === "/api/meals") {
      const query = (params.get("q") || "").toLowerCase();
      const size = Number(params.get("size") || 12);
      const page = Number(params.get("page") || 1);
      const has = (key) => params.get(key) !== null;
      const found = meals.filter((meal) =>
        (!query || `${meal.name} ${meal.description} ${JSON.stringify(meal.ingredients || [])}`.toLowerCase().includes(query))
        && (!has("diet_type") || meal.diet_type === params.get("diet_type"))
        && (!has("meal_type") || meal.meal_type === params.get("meal_type"))
        && (!has("category") || meal.category === params.get("category"))
        && (!has("min_cal") || meal.calories >= Number(params.get("min_cal")))
        && (!has("max_cal") || meal.calories <= Number(params.get("max_cal"))));
      if (sorters[params.get("sort_by")]) found.sort(sorters[params.get("sort_by")]);
      return found.slice((page - 1) * size, page * size);
    }
    const needsServer = /^\/api\/(nutrition|subscriptions\/preview|meals\/\d+\/customize)/.test(url.pathname);
    const error = new Error(needsServer ? "Tính năng này chạy ở bản đầy đủ trên Render" : "Bản xem trước không có backend. Tính năng này chạy ở bản Render hoặc khi chạy trên máy.");
    error.status = 503;
    throw error;
  };
}
