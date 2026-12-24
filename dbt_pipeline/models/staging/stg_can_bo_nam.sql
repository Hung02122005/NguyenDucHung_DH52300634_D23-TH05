select
    trim(ma_can_bo_bam)   as ma_can_bo_bam,
    trim(ma_don_vi)       as ma_don_vi,
    trim(hoc_vi)          as hoc_vi,
    trim(chuc_danh)       as chuc_danh,
    trim(nam_hoc)         as nam_hoc
from {{ ref('can_bo_nam') }}
