select
    clinic_id || '-' || strftime(visit_date, '%Y-%m') as clinic_month_id,
    clinic_id,
    cast(date_trunc('month', visit_date) as date) as visit_month,
    count(*) as completed_visits,
    sum(fee) as revenue
from {{ ref("fct_appointments") }}
where status = 'completed'
group by all
