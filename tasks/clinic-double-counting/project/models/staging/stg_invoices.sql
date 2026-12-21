select invoice_id, clinic_id, clinician_id, payer_id, service_date
from {{ ref("raw_invoices") }}
