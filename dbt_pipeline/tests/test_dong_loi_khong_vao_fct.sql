-- FR-06: không dòng lỗi nào lọt vào bảng fact (nguồn của bảng chỉ số).
select l.ma_loi, l.khoa_nguon
from {{ ref('loi_khoa') }} l
join {{ ref('fct_nguoi_hoc_nam') }} f
  on l.bang_nguon = 'nguoi_hoc_nam'
 and f.ma_nguoi_hoc_bam = l.ma_doi_tuong_bam
 and f.nam_hoc = l.nam_hoc
union all
select l.ma_loi, l.khoa_nguon
from {{ ref('loi_khoa') }} l
join {{ ref('fct_can_bo_nam') }} f
  on l.bang_nguon = 'can_bo_nam'
 and f.ma_can_bo_bam = l.ma_doi_tuong_bam
 and f.nam_hoc = l.nam_hoc
