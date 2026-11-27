-- Hợp đồng gói định kỳ. is_paid: gói đã thanh toán (đang chạy, tạm dừng hoặc đã kết thúc), bỏ gói chờ thanh toán và đã hủy.
select
    id as subscription_id,
    user_id,
    plan_type,
    duration_days,
    cast(total_price as bigint) as total_price,
    cast(start_date as date) as start_date,
    cast(end_date as date) as end_date,
    status,
    renewed_from_id,
    status in ('active', 'paused', 'completed') as is_paid
from {{ source('raw', 'subscriptions') }}
