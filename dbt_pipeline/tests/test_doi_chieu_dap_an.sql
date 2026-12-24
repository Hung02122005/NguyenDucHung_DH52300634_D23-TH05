-- FR-07/FR-08: giá trị toàn trường trong core.fct_chi_so phải khớp đáp án
-- dap_an_chi_so.csv (sai số 0.005). M01-tong / M06-tong là M01 / M06 chiều toàn trường.
select d.ma_chi_so, d.nam_hoc_hoac_khoa, d.gia_tri as dap_an, c.gia_tri as bang_chi_so
from {{ ref('dap_an_chi_so') }} d
left join {{ ref('fct_chi_so') }} c
  on c.ma_chi_so = replace(d.ma_chi_so, '-tong', '')
 and c.nam_hoc   = d.nam_hoc_hoac_khoa
 and c.chieu     = 'toàn trường'
where d.chieu = 'toàn trường'
  and (c.gia_tri is null or abs(c.gia_tri - d.gia_tri) > 0.005)
