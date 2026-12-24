select
    trim(ma_don_vi)  as ma_don_vi,
    trim(ten)        as ten_don_vi
from {{ ref('dm_don_vi') }}
