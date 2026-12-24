# Tokyo electricity: what can be known the day before?

Forecast of the electricity demand of the Tokyo area for the 48 half-hours of the next day, made at 9:00 (Japan time)
the day before.

**Status: day 1 of the project. The data is collected and checked. There is no model and no result yet.**

## Done so far

- Sources, terms of use and known traps: [docs/sources.md](docs/sources.md)
- Quality of the data: [docs/data_quality.md](docs/data_quality.md)

## Run it

Tested with Python 3.14 on Windows, from this folder:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python src/collect.py
pytest
```

The original files go to `data/raw/` and are not published here.

## Sources

Demand and solar output: © 東京電力 (TEPCO). Weather forecasts: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0).
Personal, non-commercial project, not affiliated with these organisations.
