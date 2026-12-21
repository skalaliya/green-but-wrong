select clinician_id, specialty, valid_from, valid_to
from {{ ref("raw_clinicians") }}
