-- Khóa chính duy nhất trong từng bảng fact (FR-01).
select 'fct_nguoi_hoc_nam' as bang, ma_nguoi_hoc_bam || '|' || nam_hoc as khoa, count(*) as so_dong
from {{ ref('fct_nguoi_hoc_nam') }}
group by ma_nguoi_hoc_bam, nam_hoc
having count(*) > 1
union all
select 'fct_can_bo_nam', ma_can_bo_bam || '|' || nam_hoc, count(*)
from {{ ref('fct_can_bo_nam') }}
group by ma_can_bo_bam, nam_hoc
having count(*) > 1
union all
select 'fct_chi_so', ma_chi_so || '|' || nam_hoc || '|' || chieu || '|' || ma_chieu, count(*)
from {{ ref('fct_chi_so') }}
group by ma_chi_so, nam_hoc, chieu, ma_chieu
having count(*) > 1
