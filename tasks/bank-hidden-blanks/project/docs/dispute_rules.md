# How disputes are reported

- Each row in `raw_dispute_emails` is one dispute and counts once, in the month the
  email was received.
- **Disputed amount** is the total in the branch's own currency. Amounts are not
  converted between currencies.
- **Amounts unknown** counts disputes where the customer gave no amount. The text is
  blank or `n/a`. Every other text is a real amount.
- `amount_text` is written the way people write numbers in the branch's country.
  `raw_branches` gives the style:
  - `point`: the decimal mark is a point and thousands are grouped with a comma.
  - `comma`: the decimal mark is a comma and thousands are grouped with a point.
- Customers often leave out the cents, the grouping mark, or both. When cents are
  given there are always two digits.
