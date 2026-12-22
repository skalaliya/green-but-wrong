# How production is reported

- A well's production is the total volume its meter recorded, in cubic metres.
- A meter can be replaced. `raw_meter_assignments` shows which meter was on which
  well, and when. Dates are inclusive. A blank end date means the meter is still
  there.
- Every meter sends one reading a day, even when the well is shut in. A shut-in day
  has a reading of 0.
- Only metered volumes may be reported. Don't estimate a missing day. Ask the station
  operator to send its export again.
- Each station sends one export a day. `raw_station_exports` lists what arrived.
