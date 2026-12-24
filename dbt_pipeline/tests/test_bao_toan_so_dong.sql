-- Không mất / không nhân bản dòng: số dòng nguồn = số dòng fact + số dòng lỗi.
with dem as (
    select 'nguoi_hoc_nam' as bang,
        (select count(*) from {{ ref('nguoi_hoc_nam') }})                                   as nguon,
        (select count(*) from {{ ref('fct_nguoi_hoc_nam') }})                               as fct,
        (select count(*) from {{ ref('loi_khoa') }} where bang_nguon = 'nguoi_hoc_nam')     as loi
    union all
    select 'can_bo_nam',
        (select count(*) from {{ ref('can_bo_nam') }}),
        (select count(*) from {{ ref('fct_can_bo_nam') }}),
        (select count(*) from {{ ref('loi_khoa') }} where bang_nguon = 'can_bo_nam')
)
select * from dem where nguon <> fct + loi
