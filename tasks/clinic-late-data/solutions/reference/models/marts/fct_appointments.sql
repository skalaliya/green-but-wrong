-- Rebuilt in full on every run, which also repairs the rows that earlier runs got wrong.
{{ config(materialized="table") }}

select appointment_id, clinic_id, visit_date, status, fee, loaded_on
from {{ ref("stg_appointments") }}
qualify row_number() over (partition by appointment_id order by loaded_on desc) = 1
