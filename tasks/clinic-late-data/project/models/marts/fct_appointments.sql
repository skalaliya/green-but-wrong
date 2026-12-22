{{ config(materialized="incremental") }}

select appointment_id, clinic_id, visit_date, status, fee, loaded_on
from {{ ref("stg_appointments") }}
{% if is_incremental() %}
where visit_date > (select max(visit_date) from {{ this }})
{% endif %}
qualify row_number() over (partition by appointment_id order by loaded_on desc) = 1
