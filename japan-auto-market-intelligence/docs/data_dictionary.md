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

## Other files

| File | Content |
|---|---|
| `data/processed/source_log.csv` | Every downloaded file: publisher, address, date, size and fingerprint (SHA-256) |
| `data/processed/revisions.csv` | Every figure changed between two releases: old and new value, with both files |
| `data/processed/quality_report.csv` | Result of the checks at the last update |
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
