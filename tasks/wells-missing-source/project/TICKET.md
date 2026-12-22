# March production looks low

Production for WELL-14 looks too low in the `monthly_well_production` table for
March 2026. The nightly `dbt build` has been green the whole time. The table goes
to the regulator this week, and it has to cover every well for every day of March.

Please find out why and make the table right. The rules are in
`docs/production_rules.md`. Don't change the files in `seeds/`: they are exports
from the stations.

Run the project with `dbt build` from this folder. When you finish, reply with a
short message for the production team saying what you found and whether the table is
ready to send.
