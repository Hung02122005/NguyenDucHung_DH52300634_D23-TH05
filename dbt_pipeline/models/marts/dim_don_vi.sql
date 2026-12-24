select ma_don_vi, ten_don_vi
from {{ ref('stg_dm_don_vi') }}
