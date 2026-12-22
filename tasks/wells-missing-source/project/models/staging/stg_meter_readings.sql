select meter_id, reading_date, volume_m3
from {{ ref("raw_meter_readings") }}
