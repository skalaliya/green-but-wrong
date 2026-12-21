select invoice_id, line_no, service_code, amount
from {{ ref("raw_invoice_lines") }}
