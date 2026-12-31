# Sources and terms of use

Checked on 25 December 2026 by opening each page or file.

| Source | Content | Period | Step |
|---|---|---|---|
| [TEPCO, supply and demand](https://www.tepco.co.jp/forecast/html/area_jukyu-j.html) | Demand, solar output, solar curtailment, other sources (average MW) | From February 2024 | 30 minutes |
| [TEPCO, older files](https://www.tepco.co.jp/forecast/html/area_jukyu_p-j.html) | Same subjects, other format and unit | April 2016 to January 2024 | 1 hour |
| [TEPCO, official forecast](https://www.tepco.co.jp/forecast/html/area-download-j.html) | Forecast of demand and of wind and solar output | Monthly archives; July 2024 opened | 30 minutes |
| [Open-Meteo, single runs](https://open-meteo.com/en/docs/single-runs-api) | ECMWF forecasts exactly as calculated at a given hour | From 14 March 2024 | 1 hour |
| [Open-Meteo, previous runs](https://open-meteo.com/en/docs/previous-runs-api) | Forecasts made a fixed time ahead | Most models from January 2024 | 1 hour |
| [Open-Meteo, historical weather](https://open-meteo.com/en/docs/historical-weather-api) | ERA5: past weather, reconstructed. To judge the forecasts, and to study 2016 to March 2024 | From 1940 | 1 hour |
| [Japan Meteorological Agency](https://www.data.jma.go.jp/stats/etrn/index.php) | Temperature measured at Tokyo, Yokohama and Utsunomiya. Only to check ERA5 | March 2024 to November 2025 | 1 day |
| 2020 census, Statistics Bureau of Japan, in this [Ministry of Health table](https://www.mhlw.go.jp/toukei/saikin/hw/eisei/20/dl/sanko2.pdf) | People living in each prefecture | 1 October 2020 | - |

The weather of the area is the average of eight cities, weighted by the population of their prefecture. This assumes that
electricity follows population: factories and the part of Shizuoka supplied by TEPCO are not represented.

## The daily forecast and the app

- The branch `energy-daily` holds forecasts and errors only. The TEPCO files are downloaded again at each run and never kept on GitHub.
- The app reads TEPCO's current file when a page is opened, and draws the real demand next to the forecast with its source. It does
  not store it or offer it for download.
- The weather archive is kept between two runs in the cache of GitHub Actions.

## Why 9:00 the day before

Bids on the JEPX day-ahead market close at **10:00 the day before delivery** (trading rules, article 16, version of
31 August 2026, on the [JEPX website](https://www.jepx.jp/)). A forecast made at 9:00 is still useful to a buyer.

## Terms of use

| Source | What the site says | Consequence here |
|---|---|---|
| TEPCO | The [general terms](https://www.tepco.co.jp/legal/) ask for written permission beyond private use. The [request page](https://www.tepco.co.jp/info/rep-j.html) says that non-commercial and personal use needs no request if the 東京電力 copyright is shown | Credit shown. Original files not published. Whether a public portfolio is "personal use" is our reading, not confirmed by TEPCO |
| Open-Meteo | [Free for non-commercial use](https://open-meteo.com/en/terms), under 10,000 calls a day, CC BY 4.0 | Credit shown |
| Japan Meteorological Agency | Source to be named and processing to be mentioned, according to the pages of its local offices. The full terms were not read | Credit shown. Original values not published |
| JEPX | Use allowed if the source is named. Nothing explicit on redistribution. Links should point to the home page | Source named. Only our own results are published, no original price |
| Imbalance prices ([website](https://www.imbalanceprices-cs.jp/) of the grid operators) | Conditions to accept before entering. Rights reserved to the operators, no guarantee of accuracy. Nothing explicit on reuse | Accepted on 27 December 2026. December 2024 to November 2025 only. Only our own results are published, no original price |

**About the imbalance prices** (from the FAQ of the website and the files):
- The price is the same for a shortage and for a surplus: the FAQ says so (question 1-8), and it is true in every half-hour used.
- The upper limit rose to 300 yen per kWh in October 2026. The final test year therefore covers two sets of rules.
- Prices are corrected after publication. The latest version of each month was used, downloaded on 27 December 2026.
- Not confirmed: the FAQ does not say whether the prices include tax. Both prices are used as published.

## Access from GitHub Actions

Tested on 25 December 2026 with `.github/workflows/energy-access-test.yml`.

| Source | Result |
|---|---|
| TEPCO, supply and demand | Works |
| Open-Meteo, single runs and previous runs | Works |
| TEPCO, archive of the official forecast | **Refused (HTTP 403)**, although it opens from a computer in Japan |

The daily forecast does not need the refused source. A comparison with TEPCO has to be prepared on a computer.
One successful test does not prove that access will always work.

## Data traps found

1. **"Previous day 1" weather would be a leak.** Open-Meteo defines it as the value predicted 24 hours before each
   hour. For 18:00 on day D it was made at 18:00 on D-1, after our 9:00 limit. This project uses the ECMWF run of
   21:00 (Japan time) on D-2. Runs are published 4 to 6 hours after they start.
2. **The archived TEPCO forecast may not be the one of the day before.** TEPCO says it publishes it in the evening of
   D-1, but the archived file for 1 July 2024 was written at 23:39 on that same day. In both cases it is later than
   9:00 on D-1, so it cannot be compared on equal terms.
3. **At 9:00, most of the previous day is unknown.** TEPCO plans to publish each half-hour within one hour, so
   demand is known up to about 8:00 on D-1.
4. **TEPCO corrects past values without notice** and does not provide the old ones. Our tests use corrected values,
   while a real forecast used the first ones. `src/tepco.py` keeps every replaced file from now on.
5. **Demand is measured on the grid.** Solar power consumed where it is produced is not in it.
6. **Open-Meteo calls its older ECMWF runs "hindcasts"**: they may differ slightly from what was published at the time.
