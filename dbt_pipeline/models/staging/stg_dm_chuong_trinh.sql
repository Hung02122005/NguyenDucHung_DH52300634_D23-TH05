select
    trim(ma_ctdt)                   as ma_ctdt,
    trim(ma_nganh)                  as ma_nganh,
    cast(nam_ap_dung as integer)    as nam_ap_dung,
    cast(so_nam_chuan as integer)   as so_nam_chuan
from {{ ref('dm_chuong_trinh') }}
