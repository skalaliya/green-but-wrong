# How email volume is reported

- An email counts on the calendar day it was received at head office in Sydney.
  This applies to every mailbox, wherever its team sits.
- Sydney observes daylight saving, which ended on Sunday 5 April 2026.
- **Replied same day** counts emails whose reply was sent on the same Sydney
  calendar day that the email was received. Emails with no reply don't count.
- Every email counts once. There are no duplicates in the export.

## Where the times come from

`raw_emails` has two sources, shown in the `source` column. Neither one writes a
time zone.

- `live` is the feed from the mail server. It writes UTC.
- `archive` is the old Perth desktop tool. The disputes team in Perth used it until
  their mailbox moved to the live feed. It writes the time on the Perth office
  clock, for both received and replied. Perth has no daylight saving.
