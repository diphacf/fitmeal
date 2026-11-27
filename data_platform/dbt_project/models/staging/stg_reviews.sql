-- Đánh giá món; chỉ giữ cột số, không mang nội dung bình luận hay người viết sang kho phân tích.
select
    id as review_id,
    meal_id,
    rating
from {{ source('raw', 'reviews') }}
