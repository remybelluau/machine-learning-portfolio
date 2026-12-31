# Data quality

Files downloaded on 25 December 2026. Full list of checks: `data/processed/quality_report.csv`, rebuilt by
`python src/collect.py`. This page and the report give counts, not TEPCO figures.

| Check | Result |
|---|---|
| TEPCO files | 35 of 35 months, February 2024 to December 2026 |
| Half-hours checked | 50,784, until 24 December 2026 included |
| Missing, duplicated, empty or impossible values | 0 |
| Strange values, development period only | 0 |
| Weather archive, one day a month from March 2024 | 34 days of 34 complete, 8 places, 4 variables |
| Weather archive, development period | 625 days of 625 complete, 16 March 2024 to 30 November 2025 |

The older hourly files (`src/tepco_hourly.py`) hold 68,688 hours, April 2016 to January 2024: none missing, duplicated or
impossible. Two jumps above 8,000 MW in an hour, at 8:00 on 1 and 2 August 2022, were looked at and kept. The junction
with the recent files, on 1 February 2024, is continuous. The highest hour of a day is 0.3% below its highest
half-hour on average, so peaks are compared by hour everywhere.

## How to read it

- **Until the final test of 27 December 2026, the test year (December 2025 to November 2026) was only checked for its format.** No chart, no average, no
  model has used it. It will be used once, on day 5.
- **The development period has one full winter,** 2024-25, plus February 2024, and forecasts from the ECMWF archive
  only start in March 2024. Conclusions about winter peaks will be fragile.
- **Solar curtailment is zero in every half-hour until the end of November 2025.** The development period therefore says
  nothing about days when solar output is limited on purpose.
- The limits used for "impossible" and "strange" values were chosen by hand and are written in `src/quality.py`.

## Not checked yet

- The weather archive of the test year was only sampled before the final test. It was then downloaded: no day and no value is missing.
- The difference between forecast and observed weather.
- How much TEPCO corrects its figures after the first publication: this needs several weeks of downloads.
