select
    well_id || '-' || strftime(read_at, '%Y-%m') as well_month_id,
    well_id,
    cast(date_trunc('month', read_at) as date) as reading_month,
    count(*) as readings,
    round(avg(pressure_kpa), 1) as avg_pressure_kpa,
    round(max(pressure_kpa), 1) as max_pressure_kpa
from {{ ref("stg_readings") }}
group by all
