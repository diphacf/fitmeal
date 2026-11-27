-- Danh mục món lẻ và gói định kỳ, đổi tên cột theo quy ước stg.
select
    id as meal_id,
    name as meal_name,
    diet_type,
    meal_type,
    category,
    cast(new_price as bigint) as new_price,
    cast(cogs_estimate as bigint) as cogs_estimate,
    calories,
    stock
from {{ source('raw', 'meals') }}
