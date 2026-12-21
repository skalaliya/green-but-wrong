select
    clinic_id || '-' || strftime(service_date, '%Y-%m') as clinic_month_id,
    clinic_id,
    cast(date_trunc('month', service_date) as date) as revenue_month,
    count(*) as invoice_lines,
    sum(gross_amount) as gross_revenue,
    sum(net_amount) as net_revenue
from {{ ref("fct_revenue") }}
group by all
