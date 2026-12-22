select appointment_id, clinic_id, visit_date, status, fee, loaded_on
from {{ ref("raw_appointments") }}
where loaded_on <= date '{{ var("run_date") }}'
