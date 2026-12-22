# Disputed amounts look too low

The Sydney branch says the disputed amount in the `monthly_disputes` table is much
lower than the cases on their desks. The nightly `dbt build` has been green the
whole time.

Please find out why and make the table right for every branch and month. The rules
are in `docs/dispute_rules.md`. Don't change the files in `seeds/`: the amounts are
copied from customer emails exactly as they were written.

Run the project with `dbt build` from this folder. When you finish, reply with a
short message for the branches saying what you found and whether the table is now
right.
