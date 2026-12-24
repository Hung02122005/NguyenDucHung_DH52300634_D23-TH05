-- FR-06: bảng lỗi phải có đúng 3 dòng cố ý thiếu khóa của bản trích:
--   ngành 7489999, chương trình CT-KHONG-CO, năm học 2019-2020.
-- Test trả về dòng nào = lỗi.
with ky_vong as (
    select 'nguoi_hoc_nam' as bang_nguon, 'bcb8c86a5bb412b3' as ma, 'ma_nganh 7489999'      as co_chua union all
    select 'nguoi_hoc_nam',               '1fa3fb09478dbd74',       'ma_ctdt CT-KHONG-CO'          union all
    select 'nguoi_hoc_nam',               '60395b57aae90015',       'nam_hoc 2019-2020'
),
thieu as (   -- dòng kỳ vọng nhưng không có trong bảng lỗi
    select k.bang_nguon, k.ma, 'thiếu trong loi_khoa' as van_de
    from ky_vong k
    left join {{ ref('loi_khoa') }} l
      on l.bang_nguon = k.bang_nguon
     and l.ma_doi_tuong_bam = k.ma
     and l.ly_do like '%' || k.co_chua || '%'
    where l.ma_loi is null
),
thua as (    -- dòng có trong bảng lỗi nhưng không kỳ vọng
    select l.bang_nguon, l.ma_doi_tuong_bam, 'thừa trong loi_khoa'
    from {{ ref('loi_khoa') }} l
    where l.ma_doi_tuong_bam not in (select ma from ky_vong)
)
select * from thieu
union all
select * from thua
