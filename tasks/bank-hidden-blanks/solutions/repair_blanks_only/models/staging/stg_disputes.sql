select
    emails.email_id,
    emails.branch,
    emails.received_on,
    coalesce(
        try_cast(emails.amount_text as decimal(12, 2)),
        case branches.number_style
            when 'point' then try_cast(replace(emails.amount_text, ',', '') as decimal(12, 2))
            when 'comma' then try_cast(
                replace(replace(emails.amount_text, '.', ''), ',', '.') as decimal(12, 2)
            )
        end
    ) as amount
from {{ ref("raw_dispute_emails") }} as emails
inner join {{ ref("raw_branches") }} as branches on emails.branch = branches.branch
