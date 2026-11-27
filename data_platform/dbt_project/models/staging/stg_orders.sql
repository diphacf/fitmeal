-- Chỉ giữ đơn đã thanh toán: quy ước doanh thu của dự án.
select
    id as order_id,
    user_id,
    subscription_id,
    order_type,
    sales_channel,
    cast(total_price as bigint) as total_price,
    cast(shipping_fee as bigint) as shipping_fee,
    cast(platform_fee as bigint) as platform_fee,
    cast(created_at as timestamp) as created_at,
    date_diff('month', date '{{ var("plan_start_month") }}', cast(created_at as date)) + 1 as plan_month
from {{ source('raw', 'orders') }}
where status = 'paid'
