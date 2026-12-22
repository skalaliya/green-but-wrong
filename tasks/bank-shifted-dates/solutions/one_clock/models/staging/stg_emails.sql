select
    email_id,
    mailbox,
    timezone('Australia/Sydney', timezone('UTC', received_at)) as received_at,
    timezone('Australia/Sydney', timezone('UTC', replied_at)) as replied_at
from {{ ref("raw_emails") }}
