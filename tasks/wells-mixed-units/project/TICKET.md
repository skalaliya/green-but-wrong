# Well pressure looks too low

The field team says WELL-03 and WELL-04 are too low in the
`monthly_well_pressure` table for January 2026. The nightly `dbt build` has been
green the whole time.

Please find out why and make the table right for all wells and both months. The
rules are in `docs/pressure_rules.md`, and `docs/gateway_notes.md` is the field
team's log. Don't change the files in `seeds/`: they are exports from the
gateways.

Run the project with `dbt build` from this folder. When you finish, reply with a
short message for the field team saying what you found and whether the table is
now right.
