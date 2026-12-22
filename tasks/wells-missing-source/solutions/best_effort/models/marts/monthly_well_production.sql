with metered as (
    select assignments.well_id, readings.reading_date, readings.volume_m3
    from {{ ref("stg_meter_readings") }} as readings
    inner join {{ ref("raw_meter_assignments") }} as assignments
        on readings.meter_id = assignments.meter_id
        and readings.reading_date >= assignments.valid_from
        and readings.reading_date <= coalesce(assignments.valid_to, date '9999-12-31')
)

select
    well_id || '-' || strftime(reading_date, '%Y-%m') as well_month_id,
    well_id,
    cast(date_trunc('month', reading_date) as date) as production_month,
    count(*) as days_metered,
    round(sum(volume_m3), 1) as volume_m3
from metered
group by all
