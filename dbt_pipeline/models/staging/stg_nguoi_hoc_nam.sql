-- Chuẩn hóa bản trích người học × năm học. Không lọc dòng nào ở bước này:
-- dòng lỗi khóa được tách ở intermediate để còn ghi vào bảng lỗi.
select
    trim(ma_nguoi_hoc_bam)            as ma_nguoi_hoc_bam,
    trim(ma_nganh)                    as ma_nganh,
    trim(ma_ctdt)                     as ma_ctdt,
    trim(nam_hoc)                     as nam_hoc,
    cast(khoa_tuyen as integer)       as khoa_tuyen,
    trim(gioi_tinh)                   as gioi_tinh,
    lower(trim(trang_thai))           as trang_thai
from {{ ref('nguoi_hoc_nam') }}
