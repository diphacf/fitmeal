-- Doanh thu = quantity × unit_price của đơn paid. shipping_fee và platform_fee là dòng riêng, không cộng/trừ vào doanh thu.
with lines as (
    select o.plan_month, o.order_type, i.revenue, i.cogs
    from {{ ref('stg_order_items') }} i
    join {{ ref('stg_orders') }} o using (order_id)
),
revenue as (
    select
        plan_month as month,
        sum(revenue) as total_revenue,
        sum(case when order_type = 'subscription' then revenue else 0 end) as subscription_revenue,
        sum(case when order_type = 'retail' then revenue else 0 end) as retail_revenue,
        sum(cogs) as variable_cost_cogs
    from lines
    group by 1
),
fees as (
    select plan_month as month, sum(shipping_fee) as shipping_fee, sum(platform_fee) as platform_fee
    from {{ ref('stg_orders') }}
    group by 1
),
joined as (
    select
        r.*,
        f.shipping_fee,
        f.platform_fee,
        p.planned_fixed_cost as fixed_cost,
        r.total_revenue - r.variable_cost_cogs - p.planned_fixed_cost as net_profit
    from revenue r
    join fees f using (month)
    join {{ ref('plan_monthly_targets') }} p on p.month = r.month
)
select
    *,
    -100000000 + sum(net_profit) over (order by month) as cumulative_cash_flow
from joined
order by month
