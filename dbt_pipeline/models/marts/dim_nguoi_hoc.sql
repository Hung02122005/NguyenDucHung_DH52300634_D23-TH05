-- Một dòng / người học (mã giả). Chỉ lấy từ các dòng hợp lệ.
-- Thuộc tính không đổi theo năm trong bản trích (đã kiểm tra), dùng min()
-- để kết quả xác định (deterministic) nếu sau này có dữ liệu lệch.
select
    ma_nguoi_hoc_bam,
    min(gioi_tinh)   as gioi_tinh,
    min(khoa_tuyen)  as khoa_tuyen,
    min(ma_nganh)    as ma_nganh,
    min(ma_ctdt)     as ma_ctdt
from {{ ref('int_nguoi_hoc_nam_kiem_khoa') }}
where not co_loi
group by ma_nguoi_hoc_bam
