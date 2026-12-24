select
    trim(ma_nganh)   as ma_nganh,
    trim(ten)        as ten_nganh,
    trim(ma_don_vi)  as ma_don_vi
from {{ ref('dm_nganh') }}
