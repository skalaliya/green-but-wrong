select email_id, mailbox, received_at, replied_at
from {{ ref("raw_emails") }}
