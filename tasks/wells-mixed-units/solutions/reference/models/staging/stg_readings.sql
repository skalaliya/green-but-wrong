select
    readings.reading_id,
    readings.well_id,
    readings.gateway_id,
    readings.read_at,
    case
        -- Firmware 5.1 on GW-3 sent psi labelled as kPa: see docs/gateway_notes.md.
        when
            readings.gateway_id = 'GW-3'
            and readings.read_at >= timestamp '2026-02-10'
            and readings.read_at < timestamp '2026-02-24'
            then readings.pressure * 6.894757
        when coalesce(readings.unit, settings.unit) = 'psi' then readings.pressure * 6.894757
        else readings.pressure
    end as pressure_kpa
from {{ ref("raw_readings") }} as readings
left join {{ ref("stg_gateway_settings") }} as settings
    on readings.gateway_id = settings.gateway_id
    and cast(readings.read_at as date) >= settings.valid_from
    and cast(readings.read_at as date) <= coalesce(settings.valid_to, date '9999-12-31')
