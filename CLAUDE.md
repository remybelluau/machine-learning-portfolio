# Machine learning portfolio

Each project has its own folder, README, `requirements.txt` and virtual environment.
Read the README of a project before changing it.

| Folder | Purpose |
|---|---|
| `tourism-forecast-japan/` | Forecast of visitors to Japan, with a Streamlit app |
| `japan-auto-market-intelligence/` | Production forecasts and parts demand for an automotive supplier |

In both: `src/` = code, `data/raw/` = downloaded files (not in Git),
`data/processed/` = clean tables, `notebooks/` = analysis.

## Commands
Run them from the project folder, with its `.venv` activated.

**tourism-forecast-japan** (Python 3.14)
```
streamlit run app/streamlit_app.py   # open the app
python src/update_month.py           # monthly update
```

**japan-auto-market-intelligence**: run in this order
```
python src/update.py      # data, quality checks, database (--offline: no download)
python src/forecast.py    # about 5 minutes
python src/cpower.py
python src/h2power.py
python src/accounts.py
python src/powerbi.py
pytest
```

## Checks before a commit
- Automotive: `pytest` passes. Report skipped tests: some need JADA data.
- Tourism: no automated tests yet. Start the app and check the pages affected.
- If results change, update the figures in the READMEs.

## Data rules
- Never invent a figure. Every input has a source, and assumptions are labelled as such.
- Never edit `data/processed/` by hand: run the script that creates it.
- Never change past rows of `tourism-forecast-japan/data/processed/forecast_log.csv`.
- JADA data must not be republished. Keep it in `data/processed/local/` and
  `notebooks/local/`, including any result or screenshot that shows it.
- Never force-add a file ignored by Git.
- The tourism test period (November 2025 to October 2026) has already been used:
  do not present a new score on it as neutral proof.

## Git
- The live tourism app follows `main`: merging updates the public app.
- Work on a branch and open a pull request. One commit per step, message in English.
