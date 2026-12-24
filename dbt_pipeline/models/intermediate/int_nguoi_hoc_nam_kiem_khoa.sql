-- Kiểm tra từng dòng người học × năm học với các khóa bắt buộc (FR-06):
--   ma_nganh  -> dm_nganh
--   ma_ctdt   -> dm_chuong_trinh (và CTĐT phải thuộc đúng ngành của dòng)
--   nam_hoc   -> dm_nam_hoc
-- Mỗi dòng nguồn ra đúng 1 dòng ở đây, kèm cờ co_loi và lý do (gộp nếu nhiều lỗi).
with src as (
    select * from {{ ref('stg_nguoi_hoc_nam') }}
),

kiem as (
    select
        s.*,
        n.ma_don_vi,
        (n.ma_nganh is null)                                   as thieu_nganh,
        (c.ma_ctdt is null)                                    as thieu_ctdt,
        (c.ma_ctdt is not null and c.ma_nganh <> s.ma_nganh)   as ctdt_sai_nganh,
        (y.nam_hoc is null)                                    as thieu_nam_hoc
    from src s
    left join {{ ref('stg_dm_nganh') }}         n on n.ma_nganh = s.ma_nganh
    left join {{ ref('stg_dm_chuong_trinh') }}  c on c.ma_ctdt  = s.ma_ctdt
    left join {{ ref('stg_dm_nam_hoc') }}       y on y.nam_hoc  = s.nam_hoc
)

select
    *,
    (thieu_nganh or thieu_ctdt or ctdt_sai_nganh or thieu_nam_hoc) as co_loi,
    nullif(concat_ws('; ',
        case when thieu_nganh    then 'ma_nganh ' || ma_nganh || ' không có trong dm_nganh' end,
        case when thieu_ctdt     then 'ma_ctdt ' || ma_ctdt || ' không có trong dm_chuong_trinh' end,
        case when ctdt_sai_nganh then 'ma_ctdt ' || ma_ctdt || ' không thuộc ngành ' || ma_nganh end,
        case when thieu_nam_hoc  then 'nam_hoc ' || nam_hoc || ' không có trong dm_nam_hoc' end
    ), '') as ly_do
from kiem
