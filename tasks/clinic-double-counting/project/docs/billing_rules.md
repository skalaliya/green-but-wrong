# How clinic revenue is counted

- Revenue is counted per invoice line. Every line in `raw_invoice_lines` counts
  exactly once, in the month of the invoice's service date.
- An invoice can hold the same service twice at the same price, for example when
  both knees are scanned. Those are two real charges.
- **Gross revenue** is the line amount.
- **Net revenue** is the line amount multiplied by the payer's contract rate,
  rounded to the cent on each line.
- The contract that applies is the one in force on the service date. If more than
  one is in force, the one signed most recently applies.
- A clinician's specialty is the one they held on the service date.
- Start and end dates are inclusive. A blank end date means still in force.
