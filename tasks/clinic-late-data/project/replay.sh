#!/bin/sh
# Repeat the weekly production runs on a new local database.
set -e
cd "$(dirname "$0")"
rm -f visits.duckdb visits.duckdb.wal
for day in 2026-03-02 2026-03-09 2026-03-16 2026-03-23 2026-03-30 2026-04-06; do
    dbt build --vars "{run_date: \"$day\"}"
done
