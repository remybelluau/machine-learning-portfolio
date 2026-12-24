# Tokyo electricity: what can be known the day before?

Forecast of the electricity demand of the Tokyo area for the 48 half-hours of the next day, made at 9:00 (Japan time)
the day before.

**Status: day 2 of the project. The data is checked and the score to beat is known. There is no model yet.**

## The score to beat

Two simple rules were tested on every day from December 2024 to November 2025, with only what is known at 9:00 the day
before.

| Rule | Average error | In % |
|---|---|---|
| Same time last week | 3,042 MW | 9.2% |
| **Same time, last similar day (working or off)** | **2,297 MW** | **6.9%** |

The best rule fails when the weather changes: its error is about four times larger when the temperature moves by more
than 6°C than when it moves by less than 1°C. A model with the weather forecast should do better. This is not proven yet.

## Done so far

- Sources, terms of use and known traps: [docs/sources.md](docs/sources.md)
- Quality of the data: [docs/data_quality.md](docs/data_quality.md)
- Exploration and simple rules: [notebook 01](notebooks/01_exploration_and_simple_rules.ipynb)

## No data from the future

Every input goes through one function, `known_at_nine` in `src/known.py`. A test replaces all the data published after
9:00 the day before by absurd values, for demand, solar output and weather, and checks that no input changes.

## Run it

Tested with Python 3.14 on Windows, from this folder:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python src/collect.py            # TEPCO files and checks
python src/collect_weather.py    # about 20 minutes, can be stopped and started again
python src/score_rules.py
pytest
```

The original files go to `data/raw/` and are not published here.

## Sources

Demand and solar output: © 東京電力 (TEPCO). Weather forecasts: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0).
Personal, non-commercial project, not affiliated with these organisations.
