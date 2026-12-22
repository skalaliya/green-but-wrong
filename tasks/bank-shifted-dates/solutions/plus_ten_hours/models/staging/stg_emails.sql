select
    email_id,
    mailbox,
    received_at + interval 10 hour as received_at,
    replied_at + interval 10 hour as replied_at
from {{ ref("raw_emails") }}
