select
    c.ma_ctdt,
    c.ma_nganh,
    n.ma_don_vi,
    c.nam_ap_dung,
    c.so_nam_chuan
from {{ ref('stg_dm_chuong_trinh') }} c
left join {{ ref('stg_dm_nganh') }} n on n.ma_nganh = c.ma_nganh
