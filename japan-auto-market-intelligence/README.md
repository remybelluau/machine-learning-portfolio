# Japan Auto Market Intelligence

A business intelligence and forecasting tool for the sales team of an automotive supplier working with Japanese carmakers.

**Status: work in progress.** The data of version 1 is collected and checked: Toyota, Honda and Nissan, monthly since
January 2019. It is loaded in a database with five KPI queries. The analysis and the forecasts come next.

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
| `src/` | Reusable code |
| `sql/` | Star schema and KPI queries, see the [database guide](docs/database.md) |
| `notebooks/` | Analysis and forecasts |
| `dashboard/` | Files for Power BI |
| `tests/` | Automatic checks |

## Set up

```bash
cd japan-auto-market-intelligence
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest
```

## Monthly update

```bash
python src/update.py
```

This one command downloads the new files, rebuilds the clean data and the database, records revised figures and prints
the result of the quality checks. Add `--offline` to work with the files already downloaded.

Data by powertrain comes from the Japan Automobile Dealers Association (JADA), which does not allow its figures to be
republished. It is not in this repository: the command above downloads it to your computer, for your own use.
