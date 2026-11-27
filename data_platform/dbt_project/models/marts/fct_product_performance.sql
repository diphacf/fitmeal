-- Hiệu quả từng món lẻ và gói định kỳ: bán bao nhiêu, doanh thu, biên lãi gộp, điểm đánh giá.

-- Số lượng, doanh thu, giá vốn của mỗi món, chỉ tính đơn paid (stg_orders đã lọc)
with sales as (
    select
        i.meal_id,
        cast(sum(i.quantity) as bigint) as quantity_sold,
        cast(sum(i.revenue) as bigint) as revenue,
        cast(sum(i.cogs) as bigint) as cogs
    from {{ ref('stg_order_items') }} i
    join {{ ref('stg_orders') }} o using (order_id)
    group by 1
),

-- Điểm trung bình và số lượt đánh giá của mỗi món
ratings as (
    select meal_id, round(avg(rating), 1) as avg_rating, count(*) as review_count
    from {{ ref('stg_reviews') }}
    group by 1
)

-- Mọi món đều có dòng (left join), món chưa bán thì số liệu bằng 0
select
    m.meal_id,
    m.meal_name,
    m.diet_type,
    m.meal_type,
    m.category,
    m.new_price,
    m.stock,
    coalesce(s.quantity_sold, 0) as quantity_sold,
    coalesce(s.revenue, 0) as revenue,
    coalesce(s.cogs, 0) as cogs,
    coalesce(s.revenue, 0) - coalesce(s.cogs, 0) as gross_profit,
    round(100.0 * (s.revenue - s.cogs) / nullif(s.revenue, 0), 1) as gross_margin_pct,
    r.avg_rating,
    coalesce(r.review_count, 0) as review_count
from {{ ref('stg_meals') }} m
left join sales s using (meal_id)
left join ratings r using (meal_id)
order by revenue desc
