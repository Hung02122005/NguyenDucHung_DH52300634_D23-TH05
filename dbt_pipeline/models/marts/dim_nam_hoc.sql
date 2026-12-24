select nam_hoc, bat_dau, ket_thuc
from {{ ref('stg_dm_nam_hoc') }}
