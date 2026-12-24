-- Bảng lỗi khóa (FR-06, DR-03): mỗi dòng nguồn không nối được khóa bắt buộc
-- ra đúng 1 dòng ở đây và KHÔNG có mặt trong các bảng fct_* / bảng chỉ số.
-- Không dùng current_timestamp để kết quả giống hệt nhau giữa các lần chạy.
with nh as (
    select
        'nguoi_hoc_nam'                                                as bang_nguon,
        'ma_nguoi_hoc_bam=' || ma_nguoi_hoc_bam || ';nam_hoc=' || nam_hoc as khoa_nguon,
        ma_nguoi_hoc_bam                                               as ma_doi_tuong_bam,
        ma_nganh,
        ma_ctdt,
        cast(null as varchar)                                          as ma_don_vi,
        nam_hoc,
        ly_do
    from {{ ref('int_nguoi_hoc_nam_kiem_khoa') }}
    where co_loi
),

cb as (
    select
        'can_bo_nam',
        'ma_can_bo_bam=' || ma_can_bo_bam || ';nam_hoc=' || nam_hoc,
        ma_can_bo_bam,
        cast(null as varchar),
        cast(null as varchar),
        ma_don_vi,
        nam_hoc,
        ly_do
    from {{ ref('int_can_bo_nam_kiem_khoa') }}
    where co_loi
)

select
    md5(bang_nguon || '|' || khoa_nguon) as ma_loi,
    *
from (
    select * from nh
    union all
    select * from cb
) u
