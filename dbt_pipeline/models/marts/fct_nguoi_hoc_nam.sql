-- Người học phân tích (DR-01): mã giả, ngành, chương trình, năm học, đơn vị.
-- Chỉ dòng nối đủ khóa; dòng lỗi nằm ở audit.loi_khoa.
select
    ma_nguoi_hoc_bam,
    nam_hoc,
    ma_nganh,
    ma_ctdt,
    ma_don_vi,
    khoa_tuyen,
    gioi_tinh,
    trang_thai
from {{ ref('int_nguoi_hoc_nam_kiem_khoa') }}
where not co_loi
