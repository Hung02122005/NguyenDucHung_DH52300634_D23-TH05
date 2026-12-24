-- FR-06: dòng lỗi khóa không đi vào bảng chỉ số.
-- (1) không có năm học / ngành nằm ngoài danh mục; (2) M01 toàn trường mỗi năm
-- bằng đúng số người học hợp lệ trong fct (không cộng dòng lỗi).
select 'năm học ngoài danh mục' as van_de, ma_chi_so, nam_hoc, ma_chieu
from {{ ref('fct_chi_so') }}
where nam_hoc not like 'khóa %'
  and nam_hoc not in (select nam_hoc from {{ ref('dim_nam_hoc') }})
union all
select 'ngành ngoài danh mục', ma_chi_so, nam_hoc, ma_chieu
from {{ ref('fct_chi_so') }}
where chieu = 'ngành' and ma_chieu not in (select ma_nganh from {{ ref('dim_nganh') }})
union all
select 'M01 khác số người học hợp lệ', c.ma_chi_so, c.nam_hoc, cast(c.gia_tri as varchar)
from {{ ref('fct_chi_so') }} c
join (select nam_hoc, count(distinct ma_nguoi_hoc_bam) as n
      from {{ ref('fct_nguoi_hoc_nam') }} group by nam_hoc) f on f.nam_hoc = c.nam_hoc
where c.ma_chi_so = 'M01' and c.chieu = 'toàn trường' and c.gia_tri <> f.n
