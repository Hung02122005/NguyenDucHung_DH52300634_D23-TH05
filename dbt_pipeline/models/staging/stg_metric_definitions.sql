-- Định nghĩa chỉ số (FR-07): mã, tên, công thức, cột nguồn, đơn vị tính.
select
    trim(ma)           as ma_chi_so,
    trim(ten)          as ten_chi_so,
    trim(cong_thuc)    as cong_thuc,
    trim(cot_nguon)    as cot_nguon,
    trim(don_vi_tinh)  as don_vi_tinh
from {{ ref('metric_definitions') }}
