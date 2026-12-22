select gateway_id, unit, valid_from, valid_to
from {{ ref("raw_gateway_settings") }}
