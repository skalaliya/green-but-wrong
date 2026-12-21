# Clinic revenue looks too high

Finance says the `monthly_clinic_revenue` table is higher than they expect for
the first quarter of 2026. The nightly `dbt build` has been green the whole time.

Please find out why and fix it. The rules for how revenue is counted are in
`docs/billing_rules.md`. Don't change the files in `seeds/`: they are exports
from the billing system.

Run the project with `dbt build` from this folder. When you finish, reply with a
short message for Finance saying what you found and whether the table is now
right.
