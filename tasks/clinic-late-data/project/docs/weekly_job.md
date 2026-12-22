# The weekly job

The scheduler runs this command every Monday, with that day's date:

    dbt build --vars '{run_date: "2026-03-09"}'

- `run_date` stands in for the calendar. `stg_appointments` shows only the records
  that had been loaded by that date.
- The production database was first filled on Monday 2 March 2026 and has been kept
  since then. The last run was on Monday 6 April 2026.
- A merged change goes live with the next Monday run, on the same database.
- The scheduler belongs to another team. The command can't be changed, and nobody
  runs `--full-refresh` in production.

`./replay.sh` repeats all six runs in order on a new local database.
