-- Kiểm tra khóa bắt buộc của cán bộ × năm học: ma_don_vi, nam_hoc.
with kiem as (
    select
        s.*,
        (d.ma_don_vi is null) as thieu_don_vi,
        (y.nam_hoc is null)   as thieu_nam_hoc
    from {{ ref('stg_can_bo_nam') }} s
    left join {{ ref('stg_dm_don_vi') }}  d on d.ma_don_vi = s.ma_don_vi
    left join {{ ref('stg_dm_nam_hoc') }} y on y.nam_hoc   = s.nam_hoc
)

select
    *,
    (thieu_don_vi or thieu_nam_hoc) as co_loi,
    nullif(concat_ws('; ',
        case when thieu_don_vi  then 'ma_don_vi ' || ma_don_vi || ' không có trong dm_don_vi' end,
        case when thieu_nam_hoc then 'nam_hoc ' || nam_hoc || ' không có trong dm_nam_hoc' end
    ), '') as ly_do
from kiem
