# Japan Auto Market Intelligence

A business intelligence and forecasting tool for the sales team of an automotive supplier working with Japanese carmakers.

**Status: work in progress.** The sources have been checked: see the [source inventory](docs/source_inventory.md). No result is published yet.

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
| `data/processed/` | Clean data |
| `docs/` | Source inventory and documentation |
| `src/` | Reusable code |
| `sql/` | Queries for the indicators |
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
