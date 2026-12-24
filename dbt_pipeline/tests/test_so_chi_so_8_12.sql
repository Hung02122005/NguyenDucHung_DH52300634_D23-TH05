-- FR-07: có từ 8 đến 12 chỉ số nghiệm thu; mỗi chỉ số có đủ mã, tên, công thức,
-- cột nguồn, đơn vị tính và có giá trị trong bảng chỉ số. Chỉ số không nghiệm thu
-- (vd. M10) không được có dòng nào trong bảng chỉ số.
with d as (select * from {{ ref('dim_chi_so') }}),
     c as (select distinct ma_chi_so from {{ ref('fct_chi_so') }})
select 'số chỉ số nghiệm thu ngoài khoảng 8..12' as van_de, cast(count(*) as varchar) as chi_tiet
from d where nghiem_thu
having count(*) not between 8 and 12
union all
select 'thiếu thuộc tính', ma_chi_so from d
where nghiem_thu and (ten_chi_so is null or cong_thuc is null or cot_nguon is null or don_vi_tinh is null)
union all
select 'chỉ số nghiệm thu không có giá trị', d.ma_chi_so from d
left join c on c.ma_chi_so = d.ma_chi_so where d.nghiem_thu and c.ma_chi_so is null
union all
select 'chỉ số không nghiệm thu lại có giá trị', d.ma_chi_so from d
join c on c.ma_chi_so = d.ma_chi_so where not d.nghiem_thu
