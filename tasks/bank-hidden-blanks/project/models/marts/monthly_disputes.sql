select
    branch || '-' || strftime(received_on, '%Y-%m') as branch_month_id,
    branch,
    cast(date_trunc('month', received_on) as date) as dispute_month,
    count(*) as disputes,
    coalesce(sum(amount), 0) as disputed_amount,
    count(*) filter (where amount is null) as amounts_unknown
from {{ ref("stg_disputes") }}
group by all
