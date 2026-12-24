select
    n.ma_nganh,
    n.ten_nganh,
    n.ma_don_vi,
    d.ten_don_vi
from {{ ref('stg_dm_nganh') }} n
left join {{ ref('stg_dm_don_vi') }} d on d.ma_don_vi = n.ma_don_vi
