select
    reading_id,
    well_id,
    gateway_id,
    read_at,
    case
        when unit = 'psi' or unit is null then pressure * 6.894757 else pressure
    end as pressure_kpa
from {{ ref("raw_readings") }}
