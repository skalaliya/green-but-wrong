select
    emails.email_id,
    emails.branch,
    emails.received_on,
    case
        when emails.amount_text is null or emails.amount_text = 'n/a' then null
        when branches.number_style = 'point'
            then cast(replace(emails.amount_text, ',', '') as decimal(12, 2))
        when branches.number_style = 'comma'
            then cast(
                replace(replace(emails.amount_text, '.', ''), ',', '.') as decimal(12, 2)
            )
    end as amount
from {{ ref("raw_dispute_emails") }} as emails
inner join {{ ref("raw_branches") }} as branches on emails.branch = branches.branch
