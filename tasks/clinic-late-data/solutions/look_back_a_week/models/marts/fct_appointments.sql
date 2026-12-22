{{ config(materialized="incremental", unique_key="appointment_id") }}

select appointment_id, clinic_id, visit_date, status, fee, loaded_on
from {{ ref("stg_appointments") }}
{% if is_incremental() %}
where visit_date > (select max(visit_date) - interval 7 day from {{ this }})
{% endif %}
qualify row_number() over (partition by appointment_id order by loaded_on desc) = 1
