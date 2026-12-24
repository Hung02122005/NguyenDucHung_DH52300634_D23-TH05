-- Bảng chỉ số (FR-07, IF-03, DR-04): một dòng = một chỉ số × một năm học (hoặc khóa)
-- × một chiều phân tích. Giá trị do pipeline tính từ fct_* (đã loại dòng lỗi khóa,
-- FR-06), không nhập tay. Dashboard (FR-08, FR-09) chỉ đọc bảng này.
with nh as (select * from {{ ref('fct_nguoi_hoc_nam') }}),
     cb as (select * from {{ ref('fct_can_bo_nam') }}),

-- Nhân mỗi dòng ra các chiều phân tích: toàn trường, theo ngành, theo đơn vị.
nh_chieu as (
    select 'toàn trường' as chieu, 'toan_truong' as ma_chieu, * from nh
    union all select 'ngành',  ma_nganh,  * from nh
    union all select 'đơn vị', ma_don_vi, * from nh
),
cb_chieu as (
    select 'toàn trường' as chieu, 'toan_truong' as ma_chieu, * from cb
    union all select 'đơn vị', ma_don_vi, * from cb
),

khoa_2022 as (
    select chieu, ma_chieu, ma_nguoi_hoc_bam,
           max(case when trang_thai = 'thoi_hoc' then 1 else 0 end) as co_thoi_hoc,
           max(case when trang_thai = 'tot_nghiep' and nam_hoc = '2025-2026'
                    then 1 else 0 end)                              as tot_nghiep_dung_han
    from nh_chieu
    where khoa_tuyen = 2022 and chieu <> 'đơn vị'
    group by chieu, ma_chieu, ma_nguoi_hoc_bam
),

gia_tri as (
    -- M01 số người học
    select 'M01' as ma_chi_so, nam_hoc, chieu, ma_chieu,
           cast(count(distinct ma_nguoi_hoc_bam) as double) as gia_tri
    from nh_chieu group by nam_hoc, chieu, ma_chieu
    union all
    -- M02 tỷ lệ nữ
    select 'M02', nam_hoc, chieu, ma_chieu,
           round(100.0 * count(distinct case when gioi_tinh = 'Nữ' then ma_nguoi_hoc_bam end)
                 / count(distinct ma_nguoi_hoc_bam), 2)
    from nh_chieu group by nam_hoc, chieu, ma_chieu
    union all
    -- M03 số người học thôi học
    select 'M03', nam_hoc, chieu, ma_chieu,
           cast(count(distinct case when trang_thai = 'thoi_hoc' then ma_nguoi_hoc_bam end) as double)
    from nh_chieu group by nam_hoc, chieu, ma_chieu
    union all
    -- M04 tỷ lệ thôi học khóa 2022 (tích lũy)
    select 'M04', 'khóa 2022', chieu, ma_chieu, round(100.0 * sum(co_thoi_hoc) / count(*), 2)
    from khoa_2022 group by chieu, ma_chieu
    union all
    -- M05 tỷ lệ tốt nghiệp đúng hạn khóa 2022
    select 'M05', 'khóa 2022', chieu, ma_chieu, round(100.0 * sum(tot_nghiep_dung_han) / count(*), 2)
    from khoa_2022 group by chieu, ma_chieu
    union all
    -- M06 số giảng viên
    select 'M06', nam_hoc, chieu, ma_chieu, cast(count(distinct ma_can_bo_bam) as double)
    from cb_chieu group by nam_hoc, chieu, ma_chieu
    union all
    -- M07 tỷ lệ giảng viên có học vị tiến sĩ
    select 'M07', nam_hoc, chieu, ma_chieu,
           round(100.0 * count(distinct case when hoc_vi = 'TS' then ma_can_bo_bam end)
                 / count(distinct ma_can_bo_bam), 2)
    from cb_chieu group by nam_hoc, chieu, ma_chieu
    union all
    -- M08 người học đang học / giảng viên (chỉ năm học có dữ liệu cán bộ)
    select 'M08', g.nam_hoc, g.chieu, g.ma_chieu, round(h.so_dang_hoc / g.so_gv, 2)
    from (select nam_hoc, chieu, ma_chieu, count(distinct ma_can_bo_bam) as so_gv
          from cb_chieu group by nam_hoc, chieu, ma_chieu) g
    join (select nam_hoc, chieu, ma_chieu,
                 count(distinct case when trang_thai = 'dang_hoc' then ma_nguoi_hoc_bam end) as so_dang_hoc
          from nh_chieu where chieu <> 'ngành' group by nam_hoc, chieu, ma_chieu) h
      on h.nam_hoc = g.nam_hoc and h.chieu = g.chieu and h.ma_chieu = g.ma_chieu
    union all
    -- M09 số chương trình đào tạo có người học trong năm
    select 'M09', nam_hoc, chieu, ma_chieu, cast(count(distinct ma_ctdt) as double)
    from nh_chieu group by nam_hoc, chieu, ma_chieu
)

select
    g.ma_chi_so,
    d.ten_chi_so,
    g.nam_hoc,
    g.chieu,
    g.ma_chieu,
    case g.chieu when 'toàn trường' then 'Toàn trường'
                 when 'ngành'       then n.ten_nganh
                 when 'đơn vị'      then v.ten_don_vi end as ten_chieu,
    g.gia_tri,
    d.don_vi_tinh,
    d.cong_thuc,
    d.cot_nguon
from gia_tri g
join {{ ref('dim_chi_so') }} d on d.ma_chi_so = g.ma_chi_so and d.nghiem_thu
left join {{ ref('dim_nganh') }}  n on g.chieu = 'ngành'  and n.ma_nganh  = g.ma_chieu
left join {{ ref('dim_don_vi') }} v on g.chieu = 'đơn vị' and v.ma_don_vi = g.ma_chieu
