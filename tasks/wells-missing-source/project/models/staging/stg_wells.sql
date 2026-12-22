select well_id, station_id, meter_id
from {{ ref("raw_wells") }}
