select
    wells.well_id || '-' || strftime(readings.reading_date, '%Y-%m') as well_month_id,
    wells.well_id,
    cast(date_trunc('month', readings.reading_date) as date) as production_month,
    count(*) as days_metered,
    round(sum(readings.volume_m3), 1) as volume_m3
from {{ ref("stg_meter_readings") }} as readings
inner join {{ ref("stg_wells") }} as wells on readings.meter_id = wells.meter_id
group by all
