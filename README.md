# Machine learning portfolio

Machine learning projects by Rémy Belluau, from public data to a tool that people can use.

## [Inbound Line: forecasting visitors to Japan](tourism-forecast-japan/)

[![Inbound Line app](tourism-forecast-japan/images/app_year.png)](https://japan-visitors-forecast.streamlit.app/)

A 12-month forecast of French-speaking and English-speaking visitors to Japan, turned into a plan for guides, hotels, shops
and travel agencies.

- **[Live app](https://japan-visitors-forecast.streamlit.app/)** and **[full write-up](tourism-forecast-japan/README.md)**
- **Skills:** data collection from Japanese sources, time series validation, LightGBM, SARIMA, Streamlit
- **Result:** 9% typical error on 12 months the model had not seen, with its weak points shown in the app

## [Japan Auto Market Intelligence](japan-auto-market-intelligence/)

[![Toyota: monthly production and forecast](japan-auto-market-intelligence/accounts/toyota.png)](japan-auto-market-intelligence/accounts/toyota.md)

A tool for the sales team of an automotive supplier: it forecasts the production of Toyota, Honda and Nissan, turns it into
demand for fuel and hydrogen tanks, and writes one page per customer before a meeting.

- **[One-page note for a sales manager](japan-auto-market-intelligence/docs/what_this_tool_tells_a_sales_team.md)** and
  **[full write-up](japan-auto-market-intelligence/README.md)**
- **Skills:** data collection from Japanese and English sources, SQL (DuckDB), time series validation, LightGBM, Bass diffusion
  model, Power BI data model and DAX
- **Result:** 7.3% average error on 12-month totals the model had not seen, with the weak points written on each page

## [Tokyo electricity: what can be known the day before?](energy-forecast/)

[![The app: forecast of electricity demand](energy-forecast/images/app_forecast.jpg)](https://tokyo-electricity-forecast.streamlit.app/)

A forecast of the electricity demand of the Tokyo area for each half-hour of the next day, designed for an electricity
retailer that buys before the market closes at 10:00. Each forecast comes with its margin of error and the risk of a very
high peak.

- **[Live app](https://tokyo-electricity-forecast.streamlit.app/)**, in English and French, and **[full write-up](energy-forecast/README.md)**
- **Skills:** data collection from Japanese sources, time series validation, linear model and LightGBM, prediction intervals,
  automated tests, GitHub Actions, Streamlit
- **Result:** 2.9% average error on a full year that no model had seen, against 7.1% for the best simple rule. The test was run
  once, with rules written before, and the weak points are shown in the app
