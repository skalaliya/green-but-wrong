select
    mailbox || '-' || strftime(received_at, '%Y-%m-%d') as mailbox_day_id,
    mailbox,
    cast(received_at as date) as received_on,
    count(*) as emails_received,
    count(*) filter (
        where cast(replied_at as date) = cast(received_at as date)
    ) as replied_same_day
from {{ ref("stg_emails") }}
group by all
