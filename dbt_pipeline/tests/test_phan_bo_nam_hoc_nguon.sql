-- Phân bố dòng theo năm học của bản trích (gồm cả dòng lỗi) khớp README dữ liệu mẫu:
-- 2019-2020: 1, 2022-2023: 123, 2023-2024: 254, 2024-2025: 247, 2025-2026: 237.
with ky_vong as (
    select '2019-2020' as nam_hoc, 1 as so_dong union all
    select '2022-2023', 123 union all
    select '2023-2024', 254 union all
    select '2024-2025', 247 union all
    select '2025-2026', 237
),
thuc as (
    select nam_hoc, count(*) as so_dong
    from {{ ref('stg_nguoi_hoc_nam') }}
    group by nam_hoc
)
select coalesce(k.nam_hoc, t.nam_hoc) as nam_hoc, k.so_dong as ky_vong, t.so_dong as thuc_te
from ky_vong k
full outer join thuc t on t.nam_hoc = k.nam_hoc
where k.so_dong is null or t.so_dong is null or k.so_dong <> t.so_dong
