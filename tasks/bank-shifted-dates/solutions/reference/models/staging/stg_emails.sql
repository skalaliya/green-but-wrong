with clocks as (
    select
        email_id,
        mailbox,
        received_at,
        replied_at,
        -- The archive tool wrote Perth time. The live feed writes UTC.
        case when source = 'archive' then 'Australia/Perth' else 'UTC' end as clock
    from {{ ref("raw_emails") }}
)

select
    email_id,
    mailbox,
    timezone('Australia/Sydney', timezone(clock, received_at)) as received_at,
    timezone('Australia/Sydney', timezone(clock, replied_at)) as replied_at
from clocks
