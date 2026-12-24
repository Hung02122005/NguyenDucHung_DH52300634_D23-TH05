-- FR-03: bản trích và kho không có họ tên, số định danh, email hoặc số điện thoại.
-- (1) không có tên cột nhạy cảm; (2) mã người học / cán bộ là mã băm 16 ký tự hex;
-- (3) không có giá trị trông như email, số điện thoại (0 + 9 số), CMND/CCCD (9 hoặc 12 số).
with cot_cam as (
    select table_schema, table_name, column_name, 'tên cột nhạy cảm' as van_de
    from information_schema.columns
    where table_schema in ('raw', 'staging', 'intermediate', 'core', 'audit')
      and (
           lower(column_name) like '%ho_ten%'   or lower(column_name) like '%hoten%'
        or lower(column_name) like '%ho_va_ten%'
        or lower(column_name) like '%email%'    or lower(column_name) like '%sdt%'
        or lower(column_name) like '%dien_thoai%' or lower(column_name) like '%phone%'
        or lower(column_name) like '%cccd%'     or lower(column_name) like '%cmnd%'
        or lower(column_name) like '%dinh_danh%' or lower(column_name) like '%ngay_sinh%'
      )
),
ma_sai as (
    select 'raw', 'nguoi_hoc_nam', ma_nguoi_hoc_bam, 'mã người học không phải hex16'
    from {{ ref('nguoi_hoc_nam') }}
    where length(ma_nguoi_hoc_bam) <> 16
       or translate(lower(ma_nguoi_hoc_bam), '0123456789abcdef', '') <> ''
    union all
    select 'raw', 'can_bo_nam', ma_can_bo_bam, 'mã cán bộ không phải hex16'
    from {{ ref('can_bo_nam') }}
    where length(ma_can_bo_bam) <> 16
       or translate(lower(ma_can_bo_bam), '0123456789abcdef', '') <> ''
),
gia_tri as (
    select 'nguoi_hoc_nam' as bang, v from (
        select unnest([ma_nguoi_hoc_bam, ma_nganh, ma_ctdt, nam_hoc, gioi_tinh, trang_thai]) as v
        from {{ ref('nguoi_hoc_nam') }})
    union all
    select 'can_bo_nam', v from (
        select unnest([ma_can_bo_bam, ma_don_vi, hoc_vi, chuc_danh, nam_hoc]) as v
        from {{ ref('can_bo_nam') }})
),
gia_tri_nhay_cam as (
    select 'raw', bang, v, 'giá trị giống email / SĐT / số định danh'
    from gia_tri
    where v like '%@%.%'
       or regexp_full_match(v, '0[0-9]{9}')
       or regexp_full_match(v, '[0-9]{9}|[0-9]{12}')
)
select * from cot_cam
union all select * from ma_sai
union all select * from gia_tri_nhay_cam
