-- Danh mục chỉ số (FR-07). Chỉ số không có cột nguồn trong bản trích thì không
-- đưa vào danh sách nghiệm thu (SRS mục 2.4), ví dụ M10 tỷ lệ có việc làm.
select
    ma_chi_so,
    ten_chi_so,
    cong_thuc,
    cot_nguon,
    don_vi_tinh,
    (cot_nguon is not null and cot_nguon <> '(không có)') as nghiem_thu,
    case when cot_nguon is null or cot_nguon = '(không có)'
         then 'Bản trích không có cột nguồn cho chỉ số này' end as ly_do_khong_nghiem_thu
from {{ ref('stg_metric_definitions') }}
