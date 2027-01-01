# Japan Auto Market Intelligence

**Which Japanese carmaker should a supplier of fuel and hydrogen systems visit first, and what should the sales team say?**

This tool collects the monthly figures of Toyota, Honda and Nissan, forecasts their production, and turns it into demand for
fuel tanks and hydrogen tanks. It ends with one page per customer, ready for a meeting.

[![Toyota: monthly production and forecast](accounts/toyota.png)](accounts/toyota.md)

| I have... | Read |
|---|---|
| One minute | [What this tool tells a sales team](docs/what_this_tool_tells_a_sales_team.md) |
| Two minutes | The [Power BI report](#power-bi-report), in seven pages |
| Five minutes | An account sheet: [Toyota](accounts/toyota.md), [Honda](accounts/honda.md), [Nissan](accounts/nissan.md) |
| More time | The [notebooks](notebooks/) and the method below |

> Independent portfolio project, not affiliated with OP Mobility or any other company. It uses **public data and illustrative
> assumptions, labelled as such**, and no internal data.

## Main results

Data to October 2026. "Central" means the central scenario.

| Question of the sales team | Answer |
|---|---|
| Who builds the most, and with which trend? | Toyota: 9.7 million vehicles in 12 months, 7% above 2019. Honda (3.3 million) and Nissan (2.6 million) are 37% and 47% below |
| Where is volume lost? | China: 63% of the fall since 2019 |
| What to expect over 12 months? | 15.5 million vehicles for the three carmakers (central), close to the last 12 months |
| How many fuel tanks is that? | 14.5 million standard tanks (-1.5%) and 327,000 pressurised tanks for plug-in hybrids (+7%) |
| How long does the fuel tank stay solid? | At the central pace, electric cars need about 7 years to remove 10% of the demand. At the pace of last year, 4 years |
| And hydrogen? | Small and very uncertain: 700 to 17,000 trucks in Japan in 2030, 3,200 in the central scenario |
| Where is the potential? | Defend Toyota in Japan (22% of the standard tanks), grow pressurised tanks at Toyota (86% of the total) |

## Method

1. **Collect.** One command downloads the Excel and PDF files of the carmakers, reads the Japanese and English headers, and
   keeps the source, the date and every revision of a figure.
2. **Check.** Duplicates, missing months, totals against the published ones, sudden changes. Known breaks (COVID, parts
   shortage, changes of method) are [listed with their source](data/reference/series_breaks.csv).
3. **Store.** A star schema in DuckDB, with [five KPI queries](docs/database.md) in SQL.
4. **Forecast.** Four methods compete on the past. One period chooses the model, a later one measures its error.
5. **Convert into parts.** Vehicles x share of cars that need the part x parts per car.
6. **Hydrogen apart.** Too few sales for machine learning: a Bass diffusion model and three scenarios.
7. **Deliver.** Account sheets, and a Power BI report.

### Forecasts

| Test: forecasts made from October 2024 to October 2025 | Error for one month (MAPE) | Error on 12 months |
|---|---|---|
| **LightGBM (chosen)** | **14.1%** | **7.3%** |
| Average of the three models | 14.7% | 8.3% |
| Seasonal naive (method to beat) | 15.8% | 8.5% |
| SARIMA | 17.1% | 10.8% |
| ETS | 17.1% | 10.5% |

The gain over the simple method is small and fragile: the [forecast notebook](notebooks/03_forecasts.ipynb) explains why.

### Fuel systems (C-Power)

The share of electric and plug-in cars comes from the carmakers' own files. Each other input is in
[one editable table](data/reference/cpower_assumptions.csv), marked as a fact or an assumption. Details in the
[C-Power notebook](notebooks/04_cpower_fuel_systems.ipynb).

### Hydrogen (H2-Power)

| Japan, 2030 | Low | Central | High |
|---|---|---|---|
| Hydrogen trucks on the road | 700 | 3,200 | 17,000 (target reached) |
| Hydrogen tanks needed in the year, cars included | 1,000 | 4,600 | 22,800 |

The speed comes from the Toyota hybrids in Japan. Tested on these same hybrids, the model was wrong by a factor of up to 4: read
these figures as orders of magnitude. See the [H2-Power notebook](notebooks/05_h2power_hydrogen.ipynb) and
[its assumptions](data/reference/h2power_assumptions.csv).

## Power BI report

Seven pages, one question each. Click on a page to enlarge it.

| | |
|---|---|
| **1. Market:** who grows, and where? [![Market page](dashboard/images/1_market.jpg)](dashboard/images/1_market.jpg) | **2. Powertrains:** where do cars without a fuel tank grow? [![Powertrains page](dashboard/images/2_powertrains.jpg)](dashboard/images/2_powertrains.jpg) |
| **3. Forecasts:** what do we expect, and how sure are we? [![Forecasts page](dashboard/images/3_forecasts.jpg)](dashboard/images/3_forecasts.jpg) | **4. C-Power:** how many fuel tanks? [![C-Power page](dashboard/images/4_cpower.jpg)](dashboard/images/4_cpower.jpg) |
| **5. Why and what if:** what moves the demand, and what if it changes faster? [![Why and what if page, here with 10 more points of electric cars](dashboard/images/5_why_and_what_if.jpg)](dashboard/images/5_why_and_what_if.jpg) | **6. H2-Power:** how big can hydrogen be in Japan? [![H2-Power page](dashboard/images/6_h2power.jpg)](dashboard/images/6_h2power.jpg) |
| **7. Accounts:** what to say to this customer? [![Accounts page, here for Nissan](dashboard/images/7_accounts.jpg)](dashboard/images/7_accounts.jpg) | |

The numbers are shown in the French format (54,5% is 54.5%).

Page 5 splits the change of the demand into two causes, then lets the reader test a case with two sliders. In the picture, electric
cars take 10 more points of the production: 1.5 million fewer fuel tanks. This is an exercise, not a forecast. It assumes that the
extra electric cars replace cars with a standard tank.

`dashboard/` holds the [report](dashboard/report/) in the Power BI project format (text files, without the data), its
[tables](dashboard/auto_market.xlsx), [DAX measures](dashboard/measures.dax), [theme](dashboard/theme.json) and a
[guide in French](dashboard/GUIDE_POWER_BI.md) that explains how to open it. The main measures were run in Power BI and give the
same results as a [separate calculation in Python](dashboard/check_values.md).

## Limits

- **Three carmakers, not the whole industry.** Toyota includes Lexus, but not Daihatsu and Hino.
- **The forecast knows nothing about new models, plant closures or tariffs.** It is the least reliable for Honda and Nissan in
  China: about 35% of error for one month.
- **Sales are not production.** We suppose that a plant builds the mix of the market where its cars are sold.
- **Potential is in number of parts, not in euros.** Prices, current suppliers and contracts are not public.
- **SCR systems** (diesel) are only estimated for cars sold in Japan, on the user's computer. Trucks are not covered.
- **Two hydrogen inputs are weak:** the number of trucks today comes from the press, and the share of heavy trucks must still
  be confirmed in a METI document.
- Recent figures can be revised by the carmakers.

## Run it

```bash
cd japan-auto-market-intelligence
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python src/update.py     # data, quality checks, database (--offline: use the files already downloaded)
python src/forecast.py   # forecasts, scenarios, unusual months
python src/cpower.py     # demand for fuel tanks
python src/h2power.py    # scenarios for hydrogen tanks
python src/accounts.py   # one page per carmaker
python src/powerbi.py    # tables for Power BI
pytest                   # automatic checks
```

The same six commands make the monthly update.

| Folder | Content |
|---|---|
| `data/` | Clean data and reference tables, see the [data dictionary](docs/data_dictionary.md). Original files are downloaded, not republished |
| `src/`, `sql/`, `tests/` | Python code, SQL schema and queries, automatic checks |
| `notebooks/` | Analysis, forecasts, C-Power and H2-Power |
| `accounts/` | One page per carmaker, generated from the data |
| `dashboard/` | Power BI report, its tables and its measures |
| `docs/` | Note for a sales manager, data dictionary, [database](docs/database.md), [source inventory](docs/source_inventory.md) |

## Sources

| Source | Used for |
|---|---|
| [Toyota](https://global.toyota/en/company/profile/production-sales-figures/), [Honda](https://global.honda/en/investors/financial_data/monthly.html), [Nissan](https://www.nissan-global.com/EN/IR/PERFORMANCE/RESULT/) | Production, sales, exports, electrified cars or sales by model |
| [JADA](https://www.jada.or.jp/pages/342/) (日本自動車販売協会連合会) | Registrations by powertrain in Japan. Its terms do not allow republishing: the script downloads the files for private use, and no JADA table is in this repository. The [powertrain notebook](notebooks/02_powertrain_mix.ipynb) is shown without results |
| [Toyota press release, 2011](https://global.toyota/en/detail/176665) | Hybrid sales in Japan, 1997 to 2008 |
| [NeV, vehicles in use](https://www.cev-pc.or.jp/tokei/hoyuudaisu.html) and [hydrogen stations](https://www.cev-pc.or.jp/suiso_station/) | Hydrogen cars and stations in Japan |
| [Ministry of the Environment](https://www.env.go.jp/seisaku/list/ondanka_saisei/lowcarbon-h2-sc/PDF/hydrogen_policies_of_each_country.pdf), [Tokyo](https://tokyo-resilience.metro.tokyo.lg.jp/en/news/2244/), [Driving Hydrogen](https://drivinghydrogen.com/2025/05/30/japan-to-introduce-%C2%A5700-kg-hydrogen-fuel-subsidy-to-kickstart-commercial-uptake/) (press) | Hydrogen targets and trucks in use |
| [Hino](https://www.hino.co.jp/corp/news/2025/20250917-003984.html), [Full Load](https://fullload.bestcarweb.jp/news/369866), [Wikipedia](https://en.wikipedia.org/wiki/Toyota_Mirai) | Hydrogen tanks per vehicle |
| [Nissan models](data/reference/nissan_models.csv), [known events](data/reference/series_breaks.csv) | Each line has its own source |

The full list, with the terms of use and the data traps found, is in the [source inventory](docs/source_inventory.md).
