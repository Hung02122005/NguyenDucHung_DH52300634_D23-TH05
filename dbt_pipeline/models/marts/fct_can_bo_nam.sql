select
    ma_can_bo_bam,
    nam_hoc,
    ma_don_vi,
    hoc_vi,
    chuc_danh
from {{ ref('int_can_bo_nam_kiem_khoa') }}
where not co_loi
