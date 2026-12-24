select
    trim(nam_hoc)            as nam_hoc,
    cast(bat_dau as date)    as bat_dau,
    cast(ket_thuc as date)   as ket_thuc
from {{ ref('dm_nam_hoc') }}
