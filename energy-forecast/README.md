# Tokyo electricity: what can be known the day before?

Forecast of the electricity demand of the Tokyo area for the 48 half-hours of the next day, made at 9:00 (Japan time)
the day before. It is designed for an electricity retailer that buys on the day-ahead market.

**Status: models tested once on an unseen year. [The app is online](https://tokyo-electricity-forecast.streamlit.app/). The daily forecast works on GitHub, and a new schedule is on trial to have it before the market closes ([roadmap](docs/roadmap.md)).**

[![The app: forecast of 28 December 2026](images/app_forecast.jpg)](https://tokyo-electricity-forecast.streamlit.app/)

## Final result

One test, on a year that no model had seen (December 2025 to November 2026), with
[rules written and committed before](docs/test_final.md).

| Forecast | Average error | In % |
|---|---|---|
| Rule: same time last week | 2,633 MW | 8.2% |
| Rule: same time, last similar day (working or off) | 2,264 MW | 7.1% |
| Linear model | 1,047 MW | 3.3% |
| LightGBM | 1,036 MW | 3.3% |
| **Linear model, then LightGBM on what is left** | **929 MW** | **2.9%** |

- The model is 1,335 MW better than the best rule (95% interval 1,099 to 1,589), and better on 86% of the days.
- The 80% interval contains the demand 79% of the time, and the 95% interval 95% of the time.
- 23 of the 24 very high peaks were announced, with 12 false alerts.
- Solar output, in daylight: 1,047 MW of average error, against 2,189 MW for the best simple rule.
- A correction for Obon and New Year, declared before the test, reduces the error on these 31 dates from 1,292 to 1,147 MW. It is
  used in the daily forecast. Its effect on the whole year is not proven.
- Weak points: August and September (about 1,400 to 1,500 MW), and public holidays on weekdays, where the 80% interval holds only 64%.

## The daily forecast

`python src/forecast_daily.py` downloads the data, checks it, forecasts the next day and scores the days that are over. On GitHub,
[a workflow](../.github/workflows/energy-daily.yml) runs it and publishes the result on the branch
[energy-daily](https://github.com/remybelluau/machine-learning-portfolio/tree/energy-daily). GitHub starts scheduled
tasks up to 11 hours late, so the task is planned the evening before, starts during the night and
[waits for 9:05](src/wait_for_nine.py). This schedule dates from 1 January 2027: the forecasts before it came after 10:00.

- **Nothing is rewritten.** Lines are only added to [data/daily/](data/daily/), and each day is scored once.
- **Each forecast says when it was made:** `live` before the market closes at 10:00, `late` after, `rebuilt` when it was calculated
  afterwards with only what was known at 9:00. Everything before 28 December 2026 is rebuilt.
- **No forecast rather than a wrong one:** the program stops if TEPCO's file is late or has an error.
- **The whole recipe was checked** on the year of the final test ([daily_check.csv](data/processed/daily_check.csv)): 915 MW of average
  error, 80% and 95% of the half-hours inside the two intervals. This is a check of the program, not a new score.

**[The app](https://tokyo-electricity-forecast.streamlit.app/)**, in English and French, shows the forecast, its intervals, the real demand once it is known, and the track record:
To open it on a computer: `streamlit run app/streamlit_app.py`

**The Power BI report** has its data, its formulas and [a guide in French](dashboard/GUIDE_POWER_BI.md). Its three pages are [built](dashboard/report/) and checked; the titles and the conclusion are still to be reviewed.

## How it was built: the development year

The figures below come from the year used to make the choices.

Every day from December 2024 to November 2025, with only what is known at 9:00 the day before. Each month is forecast
by a model trained only on the days known when that month starts.

| Forecast | Average error | In % |
|---|---|---|
| Rule: same time last week | 3,042 MW | 9.2% |
| Rule: same time, last similar day (working or off) | 2,297 MW | 6.9% |
| LightGBM | 1,262 MW | 3.8% |
| Linear model | 1,099 MW | 3.4% |
| Linear model, then LightGBM on what is left | 973 MW | 3.0% |
| **The same, with better temperature limits** | **915 MW** | **2.8%** |

- Before the new limits, the combined model is already 1,324 MW better than the best rule (95% interval 1,056 to
  1,662), and better in each of the 12 months.
- It is also 126 MW better than the linear model alone (63 to 203): a small gain, but a clear one.
- **The weather forecast matters most.** Without it, the error of the combined model rises to 1,777 MW. It rises to
  1,568 MW without the calendar and to 1,294 MW without the recent past.
- Taken one at a time, 4 of the 24 inputs tested are clearly useful: day off, demand of this morning, heating need and
  humidity. Most of the others repeat each other.

**How sure is it?** Each forecast comes with an interval. The 80% interval contains the demand 81% of the time over the
year, and the 95% interval 96% of the time. The 80% interval is 3.0 GW wide on average. LightGBM alone promised 80% and
gave 51%: the intervals had to be corrected with the errors of the last 90 known days.

**How likely is a very high peak?** Each day gets the probability that its highest hour goes above the level that only 10%
of the days exceeded in the same season of the two years before. With an alert from 30%, 35 of the 42 very high peaks of
the year were announced, with 14 false alerts.

**How much solar power?** In daylight, the average error is 899 MW, against 1,947 MW for the best simple rule. Here the plain
linear model is the best one. Its 80% interval contains the output 81% of the time.

**What does the weather forecast cost?** The temperature is forecast with an average error of 0.8°C. If the real weather were
known in advance, the error of the demand would fall by about 15%, perhaps more: most of what is left comes from
elsewhere.

**Do companies close around Obon?** Eight summers say yes, and for longer than the official days: on working days of 10 to 12
August, the demand is 5 to 6% lower than on an ordinary day with the same weather, depending on the method. A correction learned on these years helps
around the breaks, but does not reduce the error of the whole scored year (921 MW against 915). It was therefore only a second candidate for the final test.

**What does an error cost?** For an invented retailer with 1% of the area, the errors of the model cost 70 million yen over the
year, against 120 million for the simple rule. The saving is **not proven**: its 95% interval goes from -53 to +177 million,
because errors sometimes earn money and a few days of September decide the total. The risk is clearly smaller: the worst day
costs 8 million yen instead of 23.

## What did not work on the development year

- **The first winter is weak.** In December 2024 the linear model and LightGBM, used alone, are worse than the simple
  rule: they had never seen a winter. The combined model is better, but forecasts too little demand in January 2025.
- **The intervals are too narrow on days off from Monday to Friday:** 68% inside instead of 80%, on 22 days only.
- **The solar intervals are too narrow in spring** (76% instead of 80%) and too wide in winter (88%).
- **Winter peaks cannot be judged:** there were only 3 very high ones, and 2 were not announced.
- **August is still weak.** The two worst days, 11 and 12 August 2025, just before Obon, are not explained by the weather. The
  long history shows that the demand falls every year around 12 August, but the correction tried was not kept.
- Three ideas were tried and not kept, because their gain could be luck: heat stored in buildings, weather of the
  compared days, humid heat ([notebook 03](notebooks/03_improving_the_model.ipynb)).
- There is no comparison with the official TEPCO forecast: it is published later than 9:00 the day before, so it would
  not be on equal terms ([details](docs/sources.md)).

## Done so far

- Sources, terms of use and known traps: [docs/sources.md](docs/sources.md)
- Quality of the data: [docs/data_quality.md](docs/data_quality.md)
- Exploration and simple rules: [notebook 01](notebooks/01_exploration_and_simple_rules.ipynb)
- Models, rolling validation, value of each input: [notebook 02](notebooks/02_models_and_inputs.ipynb)
- Four changes to improve the model, one kept: [notebook 03](notebooks/03_improving_the_model.ipynb)
- Intervals, and whether they keep their promise: [notebook 04](notebooks/04_intervals.ipynb)
- Probability of a very high peak: [notebook 05](notebooks/05_peak_risk.ipynb)
- Solar output: [notebook 06](notebooks/06_solar_output.ipynb)
- Quality of the weather forecast and its cost: [notebook 07](notebooks/07_weather_quality.ipynb)
- Eight years of history, Obon and New Year: [notebook 08](notebooks/08_long_history.ipynb)
- Cost of the errors for a retailer: [notebook 09](notebooks/09_cost_of_errors.ipynb)
- What errors are left: [notebook 10](notebooks/10_error_analysis.ipynb)
- **Final test:** [notebook 11](notebooks/11_final_test.ipynb)

## No data from the future

Every input goes through one function, `known_at_nine` in `src/known.py`. A test replaces all the data published after
9:00 the day before by absurd values, for demand, solar output and weather, and checks that no input changes.
Another test does the same with the training: absurd values on the scored days must not change their forecast. The
weather that really happened is used only to judge the forecasts and to study the years before March 2024. A test checks
that no forecasting file reads it.

## Run it

Tested with Python 3.14 on Windows, from this folder:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python src/collect.py            # TEPCO files and checks
python src/collect_weather.py    # about 20 minutes, can be stopped and started again
python src/score_rules.py
python src/compare_models.py     # about 15 minutes
python src/improve.py            # about 8 minutes
python src/intervals.py          # about 8 minutes
python src/tepco_hourly.py       # older files, 2016 to January 2024
python src/peak.py
python src/solar.py              # about 8 minutes
python src/collect_observed.py   # weather that happened, only to judge the forecasts
python src/weather_quality.py
python src/collect_observed.py --history
python src/history.py
python src/closures.py
python src/prices.py           # first read the top of this file: two files to download by hand
python src/cost.py
python src/error_analysis.py
python src/collect_weather.py --final-test
python src/final_test.py         # already run: it refuses to run again while its results are there
python src/daily_check.py        # about 10 minutes
python src/forecast_daily.py     # every day, after 9:00 in Japan
python src/powerbi.py
pytest
```

The original files go to `data/raw/` and are not published here.

## Sources

Demand and solar output: © 東京電力 (TEPCO). Weather forecasts and ERA5: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0),
Copernicus Climate Change Service. Measured temperatures: Japan Meteorological Agency (気象庁), processed for this project.
Prices: 日本卸電力取引所 (JEPX) and インバランス料金情報公表ウェブサイト, used for calculations only.
Personal, non-commercial project, not affiliated with these organisations.
