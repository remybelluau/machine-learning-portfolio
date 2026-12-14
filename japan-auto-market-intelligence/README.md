# Japan Auto Market Intelligence

A business intelligence and forecasting tool for the sales team of an automotive supplier working with Japanese carmakers.

**Status: work in progress.** The data of version 1 is collected and checked: Toyota, Honda and Nissan, monthly since
January 2019. It is loaded in a database with five KPI queries, an analysis, tested forecasts,
the demand for fuel tanks, scenarios for hydrogen and one page per customer. The files and the guide for the Power BI report are ready.

## Business problem

A Key Account Manager in charge of a Japanese carmaker has to know where the customer builds and sells its vehicles, how
its powertrain mix is changing, and which products have the most potential. The public data exists, but it is spread over
many websites, often in Japanese.

The tool focuses on two product families:

- **Fuel and emission systems:** fuel tanks, pressurised tanks for plug-in hybrids, SCR systems for diesel engines
- **Hydrogen:** high-pressure tanks and fuel cell systems

## Important note

This is an independent portfolio project. It relies on public data and on illustrative assumptions, labelled as such. It
uses no internal data from OP Mobility or any other company, and is not affiliated with them.

## Structure

| Folder | Content |
|---|---|
| `data/raw/` | Original files, never edited and not republished here |
| `data/processed/` | Clean data, see the [data dictionary](docs/data_dictionary.md) |
| `data/reference/` | Information written by hand, such as known breaks in the series |
| `docs/` | [Source inventory](docs/source_inventory.md) and data dictionary |
| `accounts/` | One page per carmaker, generated from the data |
| `src/` | Reusable code |
| `sql/` | Star schema and KPI queries, see the [database guide](docs/database.md) |
| `notebooks/` | Analysis and forecasts. The [powertrain notebook](notebooks/02_powertrain_mix.ipynb) has no results, because of the JADA terms |
| `dashboard/` | Tables, formulas and theme for Power BI |
| `tests/` | Automatic checks |

## Set up

```bash
cd japan-auto-market-intelligence
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest
```

## First findings

Last 12 months (November 2025 to October 2026), compared with 2019:

- **Toyota recovered, Honda and Nissan did not:** worldwide production +7%, -37% and -47%.
- **China explains 63% of the volume lost.** Honda and Nissan build more than 70% fewer vehicles there. Part of the fall
  of Nissan comes from a change of method in 2022.
- **Production in Japan is more stable** (-9%), but about 60% of what Toyota and Nissan build there is exported.

The [market analysis](notebooks/01_market_analysis.ipynb) has the charts, the seasons and the alerts still unexplained.

## Forecasts

Four methods compete on the past: seasonal naive (same month of last year), ETS, SARIMA and one LightGBM model for all the
series. One period chooses the model, a later one measures its error.

| Test: forecasts made from October 2024 to October 2025 | Error for one month (MAPE) | Error on 12 months |
|---|---|---|
| **LightGBM (chosen)** | **14.1%** | **7.3%** |
| Average of the three models | 14.7% | 8.3% |
| Seasonal naive (method to beat) | 15.8% | 8.5% |
| SARIMA | 17.1% | 10.8% |
| ETS | 17.1% | 10.5% |

The gain over the naive method is real in this test, but small and fragile. The
[forecast notebook](notebooks/03_forecasts.ipynb) explains why, with the intervals, the scenarios over 24 months and the
unusual months.

## Account sheets

One page per carmaker to prepare a customer meeting, written again from the data each month:
**[Toyota](accounts/toyota.md)**, **[Honda](accounts/honda.md)**, **[Nissan](accounts/nissan.md)**.

Each sheet gives the key figures, the forecasts, the demand for tanks and the points to discuss. The points come from simple
rules, shown on the page. A change is left out when it only comes from a new way of counting, or when it is smaller than the
usual error of the forecast.

## C-Power: demand for fuel tanks

The [C-Power notebook](notebooks/04_cpower_fuel_systems.ipynb) turns vehicles into parts, with the share of electric and
plug-in cars published by each carmaker.

| Toyota, Honda and Nissan, worldwide | Last 12 months (estimate) | Next 12 months (central) | Change |
|---|---|---|---|
| Standard fuel tanks | 14.7 million | 14.5 million | -1.5% |
| Pressurised tanks (plug-in hybrids) | 305,000 | 327,000 | +7% |

Over one year, the volume of cars matters far more than the pace of electric cars. Every assumption is in
[one editable table](data/reference/cpower_assumptions.csv), marked as a fact or an assumption.

## H2-Power: scenarios for hydrogen

The [H2-Power notebook](notebooks/05_h2power_hydrogen.ipynb) uses the Bass diffusion model, with the speed of the Toyota
hybrids. Hydrogen sells too little for machine learning.

| Japan, 2030 | Low | Central | High |
|---|---|---|---|
| Hydrogen trucks on the road | 700 | 3,200 | 17,000 (official target) |
| Hydrogen tanks needed in the year, cars included | 1,000 | 4,600 | 22,800 |

These are orders of magnitude, not forecasts: tested on the past of the hybrids, the model was wrong by a factor of up to 4.
The sources and assumptions are in [one editable table](data/reference/h2power_assumptions.csv).

## Power BI report

`dashboard/` holds what is needed to build a six-page report: [tables](dashboard/auto_market.xlsx) in a star schema,
[DAX measures](dashboard/measures.dax), a [theme](dashboard/theme.json), [check values](dashboard/check_values.md) and a
[step-by-step guide in French](dashboard/GUIDE_POWER_BI.md). Only public data is used.

## Monthly update

```bash
python src/update.py     # data, quality checks, database
python src/forecast.py   # forecasts, scenarios, unusual months
python src/cpower.py     # demand for fuel tanks
python src/h2power.py    # scenarios for hydrogen tanks
python src/accounts.py   # one page per carmaker
python src/powerbi.py    # tables for Power BI
```

The first command downloads the new files, rebuilds the clean data and the database, records revised figures and prints
the result of the quality checks. Add `--offline` to work with the files already downloaded.

Data by powertrain comes from the Japan Automobile Dealers Association (JADA), which does not allow its figures to be
republished. It is not in this repository: the command above downloads it to your computer, for your own use.
