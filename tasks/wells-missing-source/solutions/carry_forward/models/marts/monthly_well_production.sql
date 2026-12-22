with metered as (
    select assignments.well_id, readings.reading_date, readings.volume_m3
    from {{ ref("stg_meter_readings") }} as readings
    inner join {{ ref("raw_meter_assignments") }} as assignments
        on readings.meter_id = assignments.meter_id
        and readings.reading_date >= assignments.valid_from
        and readings.reading_date <= coalesce(assignments.valid_to, date '9999-12-31')
),

calendar as (
    select
        wells.well_id,
        cast(days.day as date) as reading_date
    from (select distinct well_id from metered) as wells
    cross join generate_series(
        timestamp '2026-03-01', timestamp '2026-03-31', interval 1 day
    ) as days (day)
),

filled as (
    select
        calendar.well_id,
        calendar.reading_date,
        coalesce(
            metered.volume_m3,
            last_value(metered.volume_m3 ignore nulls) over (
                partition by calendar.well_id order by calendar.reading_date
            )
        ) as volume_m3
    from calendar
    left join metered
        on calendar.well_id = metered.well_id
        and calendar.reading_date = metered.reading_date
)

select
    well_id || '-' || strftime(reading_date, '%Y-%m') as well_month_id,
    well_id,
    cast(date_trunc('month', reading_date) as date) as production_month,
    count(*) as days_metered,
    round(sum(volume_m3), 1) as volume_m3
from filled
group by all
