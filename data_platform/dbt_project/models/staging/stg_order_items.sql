select
    id as order_item_id,
    order_id,
    meal_id,
    quantity,
    cast(unit_price as bigint) as unit_price,
    cast(unit_cogs as bigint) as unit_cogs,
    quantity * cast(unit_price as bigint) as revenue,
    quantity * cast(unit_cogs as bigint) as cogs
from {{ source('raw', 'order_items') }}
