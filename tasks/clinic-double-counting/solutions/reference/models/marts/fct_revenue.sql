with contracts_in_force as (
    select
        invoices.invoice_id,
        contracts.rate
    from {{ ref("stg_invoices") }} as invoices
    inner join {{ ref("stg_payer_contracts") }} as contracts
        on invoices.payer_id = contracts.payer_id
        and invoices.service_date >= contracts.starts_on
        and invoices.service_date <= coalesce(contracts.ends_on, date '9999-12-31')
    qualify row_number() over (
        partition by invoices.invoice_id order by contracts.signed_on desc
    ) = 1
)

select
    invoices.invoice_id,
    invoices.clinic_id,
    invoices.service_date,
    lines.service_code,
    clinicians.specialty,
    lines.amount as gross_amount,
    round(lines.amount * contracts.rate, 2) as net_amount
from {{ ref("stg_invoice_lines") }} as lines
inner join {{ ref("stg_invoices") }} as invoices
    on lines.invoice_id = invoices.invoice_id
left join {{ ref("stg_clinicians") }} as clinicians
    on invoices.clinician_id = clinicians.clinician_id
    and invoices.service_date >= clinicians.valid_from
    and invoices.service_date <= coalesce(clinicians.valid_to, date '9999-12-31')
left join contracts_in_force as contracts
    on invoices.invoice_id = contracts.invoice_id
