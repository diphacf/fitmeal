-- Việc Bếp trung tâm cần biết cho ngày mai: số suất phải nấu cho gói và món lẻ sắp hết.
-- Hai loại dòng gộp chung một bảng, phân biệt bằng cột kind.

-- Suất cần nấu mỗi ngày cho gói đang chạy (mỗi gói 3 bữa)
with prep as (
    select
        'suat_goi' as kind,
        plan_type as diet_type,
        cast(null as integer) as meal_id,
        case plan_type when 'chay' then 'Gói Chay' when 'man' then 'Gói Mặn cân bằng' else 'Gói Gym' end as item_name,
        daily_meals_to_cook as quantity
    from {{ ref('fct_subscription_metrics') }}
),

-- Món lẻ sắp hết: tồn dưới 10, cùng ngưỡng với trang quản trị
low_stock as (
    select 'sap_het' as kind, diet_type, meal_id, meal_name as item_name, stock as quantity
    from {{ ref('stg_meals') }}
    where meal_type = 'retail' and stock < 10
)

select
    kind || ':' || coalesce(cast(meal_id as varchar), diet_type) as row_key,
    *
from (
    select * from prep
    union all
    select * from low_stock
)
order by kind desc, quantity
