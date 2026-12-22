# Daily email counts don't match the mailbox

The cards team counted their own mailbox for Monday 23 March 2026 and got a
different number from the `daily_mailbox_volume` table. The nightly `dbt build`
has been green the whole time.

Please find out why and make the table right for every mailbox and day. The rules
are in `docs/email_reporting.md`. Don't change the files in `seeds/`: they are
exports from the mail system.

Run the project with `dbt build` from this folder. When you finish, reply with a
short message for the cards team saying what you found and whether the table is
now right.
