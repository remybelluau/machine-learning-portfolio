# Data dictionary

One row = one figure. Only detailed rows are stored, never totals, so units can always be added up without double
counting.

## `data/processed/market_volumes.csv`

Monthly volumes of Toyota, Honda and Nissan since January 2019.

| Column | Meaning | Values |
|---|---|---|
| `maker` | Carmaker | Toyota (Lexus included, without Daihatsu and Hino), Honda, Nissan |
| `month` | First day of the month, calendar year | 2019-01-01 onwards |
| `indicator` | What is counted | `production`, `sales` (in Japan), `exports` (from Japan) |
| `region` | Where the car is built (production), sold (sales) or sent (exports) | See below |
| `vehicle_class` | `registered`, `kei`, or `all` when the publisher does not split | Split for Honda and Nissan sales only |
| `powertrain` | Always `all` in this file | |
| `units` | Number of vehicles | Whole number |
| `edition` | Month of the release used | The latest release wins |
| `source_file` | Raw file the figure comes from | See `source_log.csv` |

Exports are cars built in Japan: they are already in `production`. Never add the two.

### Regions

| Region | Toyota | Honda | Nissan |
|---|---|---|---|
| Japan | Japan | Japan | Japan |
| North America | USA, Canada, Mexico | USA, Canada, Mexico | USA, Mexico |
| Europe | All European plants, Turkey, Russia and Kazakhstan | UK and Turkey until 2021, then none | UK and Spain. France and Russia are in "Rest of the world" |
| China | China | China | China |
| Rest of the world | Latin America, other Asia, Africa, Oceania | South America, other Asia, others | Others |

For exports, China is in "Rest of the world" because Honda and Nissan do not show it on its own.

## `data/processed/local/japan_powertrain.csv` (not in Git)

New passenger cars registered in Japan since January 2022, for every maker, from JADA. Same columns, with
`indicator` = `registrations`, `region` = `Japan` and:

| `powertrain` | JADA label | Meaning |
|---|---|---|
| `petrol` | ガソリン | Petrol |
| `HEV` | ＨＶ | Hybrid |
| `PHEV` | ＰＨＶ | Plug-in hybrid |
| `diesel` | ディーゼル | Diesel |
| `BEV` | ＥＶ | Battery electric |
| `FCEV` | ＦＣＶ | Hydrogen fuel cell |
| `other` | その他 | LPG and others |

Kei cars are excluded. Cars built abroad, including by Japanese makers, are under the maker `Imported`.

## `data/processed/forecasts.csv`

Forecasts after `last_known_month`, for 24 months. Production by maker and region, and sales in Japan.

| Column | Meaning |
|---|---|
| `method` | The chosen model for months 1 to 12, `Scenario (assumptions)` for months 13 to 24 |
| `central` | Central forecast, in vehicles |
| `interval_low`, `interval_high` | 80% interval for one month, first year only |
| `low_scenario`, `high_scenario` | Use them for yearly totals, not for one month |

The assumptions are written at the top of `src/forecast.py`: the second year repeats the first one, the error grows like the
square root of time, and one-off events (type `one-off` in `series_breaks.csv`) are replaced by their usual level.

## `data/processed/powertrain_mix.csv`

Share of cars without a fuel tank and of plug-in hybrids, by maker and market, from the files of the carmakers. Two periods:
`recent` (year to date) and `year_before` (same months). Toyota gives one average for all the markets outside Japan. For
Nissan, each model is classified in `data/reference/nissan_models.csv`; kei cars are left out in Japan.

## `data/processed/cpower_demand.csv`

Parts needed by the carmakers (not the sales of one supplier), by month, maker and region of production.

| Column | Meaning |
|---|---|
| `product` | `Fuel tank` or `Pressurised fuel tank` |
| `volume_scenario` | `low`, `central`, `high`: volumes of the forecasts |
| `electrification_scenario` | `stable`, `central`, `fast`: pace of electric and plug-in cars |
| `units` | Number of parts. **Always choose one scenario of each type before adding up** |

SCR systems are only estimated for diesel passenger cars sold in Japan, in `data/processed/local/` (JADA data, not in Git).

## `data/processed/cpower_drivers.csv`

Why the demand changes between the last and the next 12 months, by product, maker and region (central scenario).

| Column | Meaning |
|---|---|
| `last_12m`, `next_12m` | Number of parts. The last 12 months are an estimate, at the mix of today |
| `production_effect` | Change due to the number of cars built, if the share of electric cars stayed the same |
| `electrification_effect` | Change due to the growing share of electric and plug-in cars. The past year is not counted |

`last_12m` + `production_effect` + `electrification_effect` = `next_12m`. For standard tanks, the electrification effect also
includes the plug-in hybrids: they move to a pressurised tank.

**Only the electric cars of the carmaker itself are counted.** When buyers in China leave Honda for an electric car of a Chinese
brand, Honda builds fewer cars: this loss is in `production_effect`.

## `data/processed/h2power_demand.csv`

Scenarios for Japan, by year (2026 to 2035) and `vehicle_type` (`light truck`, `heavy truck`, `Toyota car`). `vehicles` are new
vehicles of the year and `hydrogen_tanks` the tanks they need. **Choose one `scenario` before adding up.**

## Other files

| File | Content |
|---|---|
| `data/processed/source_log.csv` | Every downloaded file: publisher, address, date, size and fingerprint (SHA-256) |
| `data/processed/revisions.csv` | Every figure changed between two releases: old and new value, with both files |
| `data/processed/model_scores.csv` | Error of each model, on the selection and the test periods |
| `data/processed/anomalies.csv` | Unusual months: real and expected figures, and the known event if there is one |
| `data/processed/quality_report.csv` | Result of the checks at the last update |
| `data/reference/cpower_assumptions.csv` | Parts per car and pace of electrification: editable, each line is a fact or an assumption |
| `data/reference/h2power_assumptions.csv` | Tanks per vehicle, targets and scenarios for hydrogen, with sources |
| `data/reference/toyota_hybrid_1997_2008.csv` | Toyota hybrids sold in Japan, copied from a Toyota press release (rounded to 100) |
| `data/processed/toyota_electrified_history.csv` | Toyota hybrid and hydrogen cars by year, Japan and abroad |
| `data/reference/nissan_models.csv` | Nissan models that are electric or plug-in, with the source |
| `data/reference/series_breaks.csv` | Known breaks, written by hand. With their sources. The start of the COVID-19 and semiconductor periods is indicative |

## Checks made at every update

| Check | Level when it fails |
|---|---|
| No duplicate, no negative figure | error |
| No missing month, maker or region | error |
| Regions add up to the published total | error above 1%, warning below |
| Change of more than 50% on one year, outside known periods and the rebounds that follow | warning: to be explained, not corrected |

## Known issues

- **Toyota, 2024:** the older Toyota file overstates production in Europe from January to September 2024 (its regions do
  not add up to its own total). The recent file corrects it and is the one used.
- **Toyota, 2020:** the 12 months add up to 25 vehicles less than the yearly total (7,909,463 against 7,909,488).
- **Nissan, China:** DFAC, which makes commercial vehicles, leaves the figures in October 2022. Part of the fall in 2022
  and 2023 comes from this change.
- **Recent months** can still be revised by the publishers.
