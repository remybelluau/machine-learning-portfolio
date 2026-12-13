# Inbound Line: forecasting visitors to Japan

How many French-speaking and English-speaking visitors will come to Japan over the next 12 months, where will they stay,
and what should a tourism business do about it?

**[Open the live app](https://japan-visitors-forecast.streamlit.app/)**

![Forecast for the next 12 months in the app](images/app_year.png)

## Why this project

Guides, hotels, shops and travel agencies have to decide months ahead how many people to hire, which areas to cover and
what to offer. The public data that could help them exists, but it is spread over several Japanese websites and Excel
files. This project turns it into a forecast, then into a plan that can be read in one minute.

## Results

Forecast made in December 2026, with arrivals known until October 2026.

| | |
|---|---|
| **French-speaking visitors, November 2026 to October 2027** | about 523,000 (+8% on the previous 12 months) |
| **English-speaking visitors, same period** | about 5,077,000 (stable) |
| **Typical error of one month, on 12 months the model had not seen** | 9% |
| **By prefecture: error, compared with repeating the last known year** | 26% instead of 41% |

**The model helps for some visitors and not for others.** On the final test it is better than "same month last year" for
French-speaking visitors (8.5% against 11.1%), but worse for English-speaking visitors (8.9% against 7.1%). The app shows
this comparison for every group.

![Forecast against reality on the final test](images/app_check.png)

## Data

| Source | What it gives | Period |
|---|---|---|
| Japan National Tourism Organization (JNTO) | Monthly arrivals by nationality | January 2003 to October 2026 |
| Japan Tourism Agency, accommodation survey | Nights by prefecture and nationality | 2015 to September 2026 |
| Japan Tourism Agency, consumption survey | Spending, activities done and wanted | 2019, 2023 to 2025 |
| Tokyo Metropolitan Government, visitor survey | Areas and activities in Tokyo, by age | 2016 to 2019, 2023 to 2025 |
| Official calendars and the `holidays` library | Public holidays, Easter, school holidays | 2003 to 2027 |
| Open-Meteo, European Central Bank | Tokyo weather, exchange rates | tested, not kept in the model |

The groups are **nationalities, not languages**, because arrivals are counted by nationality:

- French-speaking: France. Belgium and Switzerland are left out because they are only partly French-speaking.
- English-speaking: United States, United Kingdom and Australia.
- Canada is shown on its own because it is bilingual.

## Method

1. **Predict growth, not volume.** The model predicts how much each month will grow compared with the same month one year
   before. Decision trees cannot predict a value higher than those they have seen, and arrivals keep breaking records.
2. **Hide the closed borders.** January 2020 to December 2022 says nothing about normal travel, so these months are hidden
   from the model.
3. **Use only what is known on the forecast date:** past arrivals, recent growth, month, Easter, public and school holidays.
4. **Validate in time order.** Models are compared on 9 past dates, with 12 months forecast each time. The last 12 months
   are kept apart as a final test.
5. **Learn from similar markets.** Five countries give few examples, so the model is trained on 15 distant countries. Only the
   five shown in the app are forecast.
6. **Give a range with each forecast.** The 80% interval comes from the errors made in validation.
7. **Split by prefecture.** The national forecast is multiplied by the nights per visitor of each prefecture and month.

### Models compared

Average error of one month (MAPE) over the three groups. Lower is better.

| Model | Validation | Final test |
|---|---|---|
| Same month last year | 16.3% | 9.3% |
| Linear regression | 14.3% | 10.6% |
| SARIMA | **8.1%** | 14.1% |
| LightGBM, trained on 5 countries | 9.0% | 9.2% |
| **LightGBM, trained on 15 countries (used in the app)** | 8.5% | **8.6%** |

**The first choice failed.** SARIMA won the validation, but growth slowed down sharply in 2026 and it kept extending the
old trend. LightGBM replaced it *after* the final test, and the 10 extra countries
were added later still, so its 8.6% is not neutral proof. The fair check will be the next
months published by JNTO.

**Every published forecast is kept.** From December 2026, each forecast is saved with its date in
`data/processed/forecast_log.csv` and never changed. The app compares it with the real figures once JNTO publishes them.

**No data leak was found.** Replacing every figure after the forecast date by absurd values changes nothing in the
forecasts.

**Ideas tested without a proven gain:** Tokyo weather, scheduled flights to Japan, long weekends, Japanese holidays, averaging
several models. They were left out to keep the model simple.

**The exchange rate looked like the best idea, and was rejected.** It cut the error a little before 2019 and a lot in 2024,
when the yen fell while travel was recovering, but not in the following months. It also made the model too sure of itself: on the final test, the range
meant to contain 80% of the months contained only 58% of them for English-speaking visitors. The comparison can be run
again with `python src/compare_inputs.py`.

## The app

![Map of nights by prefecture](images/app_map.png)

You choose a business, a type of visitor and a month. The app answers when they come, where they sleep, which areas of Tokyo
they visit by age, how much they spend and what they want to do next time. The yearly plan comes from simple rules written
on top of the forecast, not from machine learning, so every sentence can be checked.

## Limits

- The model cannot foresee an earthquake, a pandemic, a new visa rule or a sudden change of trend.
- September and October 2026 arrivals are JNTO estimates and may be revised.
- The accommodation survey changed in January 2026, so the split by prefecture relies on 2025. Checked on January to September
  2026, it placed 3 to 4% of the nights in the wrong prefecture.
- The Tokyo survey is not weighted, and few French visitors aged 45 or more answered it.
- What visitors say they want to do next time is not a sales forecast.

## Run it yourself

Tested with Python 3.14 on Windows.

```bash
git clone https://github.com/remybelluau/machine-learning-portfolio.git
cd machine-learning-portfolio/tourism-forecast-japan
python -m venv .venv
.venv\Scripts\activate          # macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

The prepared data is included, so the app starts straight away. To rebuild everything from the sources:

```bash
python src/download_jnto.py
python src/clean_jnto.py
python src/collect_holidays.py
python src/collect_exchange_rates.py
python src/collect_weather.py
python src/collect_stays.py
python src/collect_consumption.py
python src/collect_tokyo_survey.py
python src/make_forecast.py
python src/make_regional_forecast.py
```

### Monthly update

`python src/update_month.py` looks for new JNTO figures, checks them, compares the previous forecast with reality and
computes the next 12 months. The GitHub Actions workflow `.github/workflows/monthly-update.yml` runs it and proposes the
result in a pull request: nothing is published before a person has read the summary and accepted it.

## Project structure

```
app/         Streamlit app (reads prepared files, computes no forecast)
data/        processed/ = clean tables; raw/ = downloaded files, not published
notebooks/   01 exploration, 02 features, 03 modelling, 04 prefectures
src/         data collection, features, models, evaluation
```

## Sources and reuse

This is a personal, non-commercial project, not affiliated with or endorsed by the organisations below. All tables were
processed for this project and may differ from the official publications, which are the only reference.

- **Arrivals:** [Japan National Tourism Organization (JNTO)](https://www.jnto.go.jp/statistics/data/visitors-statistics/).
- **Nights and spending:** created by processing the
  [accommodation survey](https://www.mlit.go.jp/kankocho/tokei_hakusyo/shukuhakutokei.html) and the
  [consumption survey](https://www.mlit.go.jp/kankocho/tokei_hakusyo/gaikokujinshohidoko.html) of the Japan Tourism Agency,
  under the [Public Data License 1.0](https://www.mlit.go.jp/kankocho/sitepolicy.html).
- **Tokyo:** [Survey on Behavioral Characteristics of Foreign Tourists](https://data.tourism.metro.tokyo.lg.jp/en/data/kunibetsu/),
  Tokyo Metropolitan Government. This source has no open licence: only counts calculated for this project are published
  here, not the individual answers. Ask the source before reusing them.
- **School holidays:** French Ministry of Education ([open data](https://data.education.gouv.fr/)),
  [NSW Department of Education](https://education.nsw.gov.au/schooling/calendars) (CC BY 4.0),
  [Ontario Regulation 304](https://www.ontario.ca/laws/regulation/900304).
- **Weather:** [Open-Meteo](https://open-meteo.com/) (CC BY 4.0). **Exchange rates:**
  [European Central Bank](https://data.ecb.europa.eu/).
