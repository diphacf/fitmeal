-- Chỉ số gói định kỳ theo chế độ ăn (Mục 4.3 Chương 2): gói đang chạy, tỷ lệ gia hạn, doanh thu mỗi khách, CLV ước tính.

-- Cả 3 chế độ đều có dòng, kể cả khi chưa có gói nào
with plans as (
    select * from (values ('chay'), ('man'), ('gym')) as p(plan_type)
),

-- Đếm trên gói đã thanh toán; gói "đang chạy" là status = active
by_plan as (
    select
        plan_type,
        count(*) filter (where status = 'active') as active_subscriptions,
        count(*) as paid_subscriptions,
        count(renewed_from_id) as renewed_subscriptions,
        count(distinct user_id) as customers,
        cast(sum(total_price) as bigint) as revenue
    from {{ ref('stg_subscriptions') }}
    where is_paid
    group by 1
),

-- Tỷ lệ gia hạn (0–1) và doanh thu trung bình mỗi khách, dùng để tính CLV
rates as (
    select
        *,
        renewed_subscriptions / nullif(paid_subscriptions, 0) as renewal_rate,
        revenue / nullif(customers, 0) as avg_revenue_per_customer
    from by_plan
)

select
    p.plan_type,
    coalesce(r.active_subscriptions, 0) as active_subscriptions,
    coalesce(r.active_subscriptions, 0) * 3 as daily_meals_to_cook,
    coalesce(r.paid_subscriptions, 0) as paid_subscriptions,
    coalesce(r.renewed_subscriptions, 0) as renewed_subscriptions,
    round(100 * r.renewal_rate, 1) as renewal_rate_pct,
    coalesce(r.customers, 0) as customers,
    coalesce(r.revenue, 0) as revenue,
    cast(round(r.avg_revenue_per_customer) as bigint) as avg_revenue_per_customer,
    -- Giả định CLV: khách gia hạn với xác suất bằng tỷ lệ gia hạn, nên số lần mua kỳ vọng = 1 / (1 - tỷ lệ gia hạn)
    cast(round(r.avg_revenue_per_customer / nullif(1 - r.renewal_rate, 0)) as bigint) as estimated_clv
from plans p
left join rates r using (plan_type)
order by p.plan_type
