# Hướng dẫn Team Data & AI

> **Cập nhật 2026-11-12:** Issue #31–#35 và #37 đã làm xong trên nhánh `feature-data-hoan-thien`. Còn #36: tự tạo App Password Gmail và điền `.env` (mục #36 bên dưới). Để hiểu code đã viết, đọc [hoc_data_ai_reverse_engineering.md](hoc_data_ai_reverse_engineering.md). Phần dưới giữ làm đặc tả gốc.

Dành cho **Data 1** (`Tluan-2510`, Issue #31–#33) và **Data 2** (`diphacf`, Issue #34–#37). Tài liệu chỉ đưa khung và gợi ý; phần SQL và Python các bạn tự viết để hiểu và giải thích được khi bảo vệ.

Thứ tự nên làm: **Bước 0 → Data 1 làm #31 → Data 2 làm #34 → các việc còn lại song song.** #34 cần bảng của #31.

## Bước 0: chạy được pipeline trên máy (cả hai cùng làm)

```bash
git checkout dev
git pull origin dev
venv\Scripts\activate
pip install -r requirements.txt
python -m backend.seed
python data_platform/dlt_pipeline.py
cd data_platform/dbt_project
dbt build --profiles-dir .
cd ../..
python data_platform/mcp_server/build_ai_marts.py
```

Đang có `fitmeal_dev.db` cũ thì xóa trước khi chạy `backend.seed`. Lỗi in tiếng Việt trên Windows: chạy `set PYTHONUTF8=1` trước.

Kết quả đúng: `dbt build` báo `PASS=14`, `build_ai_marts.py` in ra `fct_monthly_financials` và `fct_plan_vs_actual`.

Xem dữ liệu bằng DuckDB:

```bash
python -c "import duckdb; c=duckdb.connect('data/fitmeal_warehouse.duckdb', read_only=True); print(c.sql('select * from raw.subscriptions limit 5'))"
```

| Bảng thô (schema `raw`) | Cột hay dùng |
|---|---|
| `orders` | `id, user_id, subscription_id, order_type, sales_channel, status, shipping_fee, platform_fee, created_at` |
| `order_items` | `order_id, meal_id, quantity, unit_price, unit_cogs, batch_code, options` |
| `meals` | `id, name, diet_type, meal_type, category, new_price, cogs_estimate, calories, stock` |
| `subscriptions` | `id, user_id, plan_type, duration_days, total_price, start_date, end_date, status, renewed_from_id` |
| `reviews` | `meal_id, rating` |

Quy ước bắt buộc: **doanh thu = `quantity × unit_price` của đơn `status = 'paid'`**, không cộng `shipping_fee`, không trừ `platform_fee`. Model `stg_orders` đã lọc sẵn đơn `paid`.

## Data 1: pipeline (#31, #32, #33)

### #31 Viết 3 model dbt còn thiếu
Tạo 3 file trong `data_platform/dbt_project/models/marts/`. Thêm staging còn thiếu vào `models/staging/` khi cần, ví dụ `stg_meals.sql`, `stg_subscriptions.sql`, theo cách viết của `stg_orders.sql`.

**`fct_product_performance.sql`**: mỗi món một dòng.

| Cột | Cách tính |
|---|---|
| `meal_id, name, diet_type, meal_type, category` | từ `raw.meals` |
| `quantity_sold` | `SUM(quantity)` của đơn paid |
| `revenue` | `SUM(quantity × unit_price)` của đơn paid |
| `gross_margin_pct` | `(revenue − SUM(quantity × unit_cogs)) / revenue × 100` |
| `avg_rating`, `review_count` | từ `raw.reviews` |

Gợi ý khung:

```sql
with sales as (
    select i.meal_id, sum(i.quantity) as quantity_sold, sum(i.revenue) as revenue, sum(i.cogs) as cogs
    from {{ ref('stg_order_items') }} i
    join {{ ref('stg_orders') }} o using (order_id)
    group by 1
),
ratings as (
    -- TODO: avg(rating), count(*) theo meal_id từ source('raw', 'reviews')
)
select ...  -- TODO: meals LEFT JOIN sales, ratings; dùng coalesce để món chưa bán ra 0
```

**`fct_subscription_metrics.sql`**: mỗi `plan_type` (chay, man, gym) một dòng.

| Cột | Cách tính |
|---|---|
| `active_subscriptions` | số gói `status = 'active'` |
| `daily_meals_to_cook` | `active_subscriptions × 3` |
| `renewal_rate_pct` | gói có `renewed_from_id` / gói không bị `cancelled` × 100 |
| `avg_revenue_per_customer` | tổng `total_price` gói không hủy / số khách khác nhau |
| `estimated_clv` | tự chọn công thức, ghi giả định vào `docs/DECISIONS.md`. Ví dụ: doanh thu trung bình mỗi khách × (1 / (1 − tỷ lệ gia hạn)) |

**`fct_kitchen_demand.sql`**: gộp 2 phần cho Bếp. Có thể dùng `union all` với cột `kind` (`'suat_goi'` hoặc `'sap_het'`), hoặc tách thành 2 model nếu dễ hơn.
- Số suất cần nấu theo `plan_type`: lấy từ `fct_subscription_metrics`.
- Món sắp hết: `raw.meals` có `meal_type = 'retail'` và `stock < 10`.

**Kiểm tra đúng chưa**: so với `mock_data/expected_kpis.json`.

| Trong expected_kpis.json | Phải bằng |
|---|---|
| `active_subscriptions` = chay 1, man 7, gym 3 | `fct_subscription_metrics.active_subscriptions` |
| `daily_meals_to_cook` = 33 | tổng `daily_meals_to_cook` |
| `renewal_rate_pct` = 40.0 (toàn bộ, không theo gói) | tính lại trên tất cả gói không hủy |
| `low_stock_meal_ids` = 8, 9, 10, 12 | món sắp hết trong `fct_kitchen_demand` |
| `revenue_by_diet` = gym 463.315.000 … | `SUM(revenue)` của `fct_product_performance` theo `diet_type` |

### #32 Mô tả cột và dbt test
Trong `models/schema.yml`, mỗi model mới cần có:
- `description` cho model và cho **mọi cột**. Claude đọc các mô tả này để hiểu bảng, nên ghi rõ đơn vị (đồng, %) và quy ước doanh thu.
- Test: `not_null` + `unique` cho khóa (`meal_id`, `plan_type`); `accepted_values` cho `plan_type`.

Xong khi: `dbt build --profiles-dir .` không có lỗi.

### #33 Dagster dùng dagster-dbt
Sửa `data_platform/dagster_app/definitions.py`: thay asset `dbt_marts` (đang gọi `dbt build` bằng subprocess) bằng `@dbt_assets` của `dagster-dbt`, để mỗi model thành một asset riêng.
- Tài liệu: tìm "dagster-dbt dbt_assets DbtProject" trên docs.dagster.io, đúng bản đã cài (`pip show dagster-dbt`).
- `ai_marts` phải chạy sau các model `fct_*`.
- Kiểm tra: `dagster dev -m data_platform.dagster_app.definitions`, mở http://localhost:3000, bấm **Materialize all**.

## Data 2: MCP và Trợ lý (#34–#37)

### #34 Hoàn thiện tool MCP
File: `data_platform/mcp_server/server.py`. Làm sau khi Data 1 có `fct_subscription_metrics` và `fct_kitchen_demand`.

1. `get_subscription_metrics()`: thay `return NOT_READY` bằng truy vấn `SELECT * FROM fct_subscription_metrics`, trả JSON như `compare_plan_vs_actual()`.
2. `forecast_central_kitchen_prep()`: đọc `fct_kitchen_demand`; trả `{"active_subscription_demand": [...], "low_stock_warnings": [...]}`.
3. `get_fitmeal_financial_overview()`: thêm `revenue_by_diet` từ `fct_product_performance` (gom theo `diet_type`).
4. Chạy lại `python data_platform/mcp_server/build_ai_marts.py`. Script chỉ copy bảng tên `fct_*`, nên model mới phải đặt tên bắt đầu bằng `fct_`.
5. Thử trên web: chạy `uvicorn backend.main:app --reload`, đăng nhập admin, vào **Quản trị → Trợ lý**, bấm cả 4 nút. Tất cả phải ra bảng số liệu, không còn chữ "chưa làm".

Không đọc bảng `raw.*` trong MCP: AI chỉ được thấy bảng tổng hợp, không có dữ liệu cá nhân (rủi ro R4).

### #36 Gửi báo cáo qua Gmail
1. Tạo App Password theo `docs/guide.md` mục 2.5.
2. Copy `.env.example` thành `.env` rồi điền `SMTP_USER`, `SMTP_APP_PASSWORD`, `ADMIN_EMAIL_RECIPIENT`, `ADMIN_EMAIL_ALLOWLIST` (email nhận nằm trong allowlist). **Không commit `.env`.**
3. Trên trang Quản trị, tick "Xuất báo cáo… gửi Email", nhập email nhận, bấm một nút Trợ lý.
4. Kiểm tra hộp thư có file CSV, rồi thử một email ngoài allowlist: phải bị từ chối.

### #35 AI_MODE=claude (tốn credit, chỉ làm khi nhóm có API key)
File: `data_platform/mcp_server/ai_client.py`, hàm `ask_claude_and_report`.
1. Đọc tài liệu "tool use" của Anthropic Python SDK; tên model đặt trong `ANTHROPIC_MODEL`, kiểm tra tên đang dùng được trên docs.claude.com.
2. Khai báo các tool (tên, mô tả, tham số) trùng với hàm trong `server.py`; mỗi lần Claude gọi tool thì chạy đúng hàm Python đó và gửi kết quả lại.
3. Dùng `SYSTEM_PROMPT` có sẵn, lặp tới khi Claude trả lời xong (giới hạn khoảng 8 lượt để không tốn tiền).
4. Trả về `{"analysis_markdown", "exported_file", "email_sent_status"}`.
5. Ghi audit cho mỗi câu SQL và email (gợi ý: ghi file log trong `REPORT_EXPORT_DIR`).
6. Đặt `AI_MODE=claude` trong `.env` để thử. Bản Render vẫn để `off`.

### #37 Test MCP khớp expected_kpis.json
File: `tests/test_mcp.py`. Hiện test tạo một file DuckDB nhỏ bằng tay. Hãy thêm test cho 2 tool mới theo cùng cách: tạo bảng `fct_subscription_metrics` với vài dòng mẫu, gọi tool, kiểm tra kết quả.

Kiểm tra số liệu thật so với `expected_kpis.json` cần cả pipeline, nên CI không chạy được. Viết thành script `scripts/check_kpis.py` để chạy tay sau pipeline: script in "OK" hoặc dòng nào lệch.

## Quy trình đưa code lên
Mỗi Issue một nhánh, ví dụ `feature-data-fct-product-performance`, rồi PR vào `dev` (xem README mục 3). Trong PR ghi `Closes #31`, dán kết quả `dbt build` hoặc ảnh chụp Trợ lý. Đổi tên bảng hoặc cột thì báo Data 2 và BA/QA.

## Gợi ý để dùng khi phỏng vấn Data Analyst
- Ghi lại câu chuyện của từng model: câu hỏi kinh doanh nào, định nghĩa chỉ số ra sao, kiểm chứng bằng cách nào (so `expected_kpis.json`, `dbt test`).
- Sau khi xong #31, làm thêm một phân tích của riêng bạn trên các bảng `fct_*`, ví dụ:
  - Đơn GrabFood/ShopeeFood còn lãi không sau phí nền tảng 18%?
  - Gói Chay biên lãi tốt nhất nhưng doanh thu thấp nhất: có nên đẩy gói Chay không?
