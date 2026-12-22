# How well pressure is reported

- Every pressure in the reporting tables is in kPa. 1 psi is 6.894757 kPa.
- Each well sends its readings through one gateway. Gateways send either kPa or
  psi, and normally label each reading with its unit.
- When the unit is blank, use the unit in `raw_gateway_settings` for that gateway
  on the date of the reading. Start and end dates are inclusive. A blank end date
  means the setting still applies.
- Every reading counts once. There are no duplicates in the export.
- Wells run at very different pressures. Healthy wells range from about 600 kPa to
  about 13,000 kPa.
