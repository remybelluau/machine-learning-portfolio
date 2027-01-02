# Roadmap

**Who is it for?** An electricity retailer in the Tokyo area. Every morning before 10:00, it can buy on the JEPX
day-ahead market the electricity that its customers will use the next day. It may correct its plan until one hour before
delivery. What still differs from reality is settled afterwards with the grid operator, as an "imbalance"
([Electricity and Gas Market Surveillance Commission, 2022](https://www.egc.meti.go.jp/info/public/pdf/20220117001b.pdf)).
A better forecast the day before means fewer late corrections.

This project forecasts the demand of the whole area. One retailer would need the data of its own customers.

| Step | Question | Status |
|---|---|---|
| 1 | Is the data available, allowed and clean? | Done |
| 2 | What is known at 9:00 the day before, and which simple rule must be beaten? | Done |
| 3 | Do models beat the rule, and which inputs matter? | Done |
| 4.1 | Can the weak points of the demand model be improved? | Done |
| 4.2 | How sure is each forecast? Intervals, and do they keep their promise? | Done |
| 4.3 | How likely is a very high peak tomorrow? | Done |
| 4.4 | How much solar power tomorrow? | Done |
| 5 | Weather: how wrong is the forecast, and how much of the demand error comes from it? | Done |
| 6 | Long history, 2016 to 2024: how have demand and winters changed? Do the days around Obon explain the errors of August? | Done |
| 7 | Prices: what does a forecast error cost a retailer? | Done |
| 8 | Error analysis. Should the correction for Obon and New Year be a second candidate? Then the final test, once, with frozen models | Done |
| 9.1 | Daily forecast, never rewritten, scored every day | Works on GitHub since 30 December 2026. GitHub starts scheduled runs several hours late: new schedule on 1 January 2027, to be checked over several days |
| 9.2 | Application in English and French | [Online](https://tokyo-electricity-forecast.streamlit.app/) since 31 December 2026 |
| 9.3 | Power BI report | Model, formulas and three pages built and checked in Power BI. Titles and conclusion to be reviewed |

The order may change. The final test year (December 2025 to November 2026) was opened once, at step 8, with [rules written before](test_final.md).
