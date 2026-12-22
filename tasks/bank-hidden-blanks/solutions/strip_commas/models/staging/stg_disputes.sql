select
    email_id,
    branch,
    received_on,
    try_cast(replace(amount_text, ',', '') as decimal(12, 2)) as amount
from {{ ref("raw_dispute_emails") }}
