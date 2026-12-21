select contract_id, payer_id, rate, signed_on, starts_on, ends_on
from {{ ref("raw_payer_contracts") }}
