"""Settings shared by every script: paths, countries, groups, random seed."""

from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

RANDOM_STATE = 42

# --- JNTO visitor arrivals ---------------------------------------------------
JNTO_PAGE_URL = "https://www.jnto.go.jp/statistics/data/visitors-statistics/"
JNTO_RAW_FILE = RAW_DIR / "jnto_visitor_arrivals.xlsx"
JNTO_CLEAN_FILE = PROCESSED_DIR / "visitor_arrivals.csv"

TOTAL_LABEL = "総数"

# Continent totals in the JNTO file: Japanese label -> English name.
REGION_TOTALS = {
    "アジア計": "Asia",
    "ヨーロッパ計": "Europe",
    "アフリカ計": "Africa",
    "北アメリカ計": "North America",
    "南アメリカ計": "South America",
    "オセアニア計": "Oceania",
    "無国籍・その他": "Stateless and other",
}

# Countries in the JNTO file: Japanese label -> (English name, continent).
COUNTRIES = {
    "韓国": ("South Korea", "Asia"),
    "中国": ("China", "Asia"),
    "台湾": ("Taiwan", "Asia"),
    "香港": ("Hong Kong", "Asia"),
    "タイ": ("Thailand", "Asia"),
    "シンガポール": ("Singapore", "Asia"),
    "マレーシア": ("Malaysia", "Asia"),
    "インドネシア": ("Indonesia", "Asia"),
    "フィリピン": ("Philippines", "Asia"),
    "ベトナム": ("Vietnam", "Asia"),
    "インド": ("India", "Asia"),
    "イスラエル": ("Israel", "Asia"),
    "トルコ": ("Turkey", "Asia"),
    "GCC6か国": ("GCC countries", "Asia"),
    "マカオ": ("Macau", "Asia"),
    "モンゴル": ("Mongolia", "Asia"),
    "その他アジア": ("Other Asia", "Asia"),
    "英国": ("United Kingdom", "Europe"),
    "フランス": ("France", "Europe"),
    "ドイツ": ("Germany", "Europe"),
    "イタリア": ("Italy", "Europe"),
    "スペイン": ("Spain", "Europe"),
    "ロシア": ("Russia", "Europe"),
    "スウェーデン": ("Sweden", "Europe"),
    "デンマーク": ("Denmark", "Europe"),
    "ノルウェー": ("Norway", "Europe"),
    "フィンランド": ("Finland", "Europe"),
    "オランダ": ("Netherlands", "Europe"),
    "スイス": ("Switzerland", "Europe"),
    "ベルギー": ("Belgium", "Europe"),
    "ポーランド": ("Poland", "Europe"),
    "オーストリア": ("Austria", "Europe"),
    "ポルトガル": ("Portugal", "Europe"),
    "アイルランド": ("Ireland", "Europe"),
    "その他ヨーロッパ": ("Other Europe", "Europe"),
    "米国": ("United States", "North America"),
    "カナダ": ("Canada", "North America"),
    "メキシコ": ("Mexico", "North America"),
    "その他北アメリカ": ("Other North America", "North America"),
    "ブラジル": ("Brazil", "South America"),
    "その他南アメリカ": ("Other South America", "South America"),
    "豪州": ("Australia", "Oceania"),
    "ニュージーランド": ("New Zealand", "Oceania"),
    "その他オセアニア": ("Other Oceania", "Oceania"),
}

# Subtotals of countries already listed above: skipped to avoid double counting.
SKIPPED_SUBTOTALS = {"中東地域", "北欧地域"}

# --- External variables ------------------------------------------------------
START_DATE = "2003-01-01"  # first month of the JNTO file

# Open-Meteo historical weather (ERA5 reanalysis), around Asakusa, Tokyo.
WEATHER_URL = "https://archive-api.open-meteo.com/v1/archive"
WEATHER_LATITUDE = 35.7148
WEATHER_LONGITUDE = 139.7967
# One single model for all years: mixing models could create a false jump.
WEATHER_MODEL = "era5"
WEATHER_RAW_FILE = RAW_DIR / "open_meteo_tokyo_daily.csv"
WEATHER_CLEAN_FILE = PROCESSED_DIR / "weather_tokyo.csv"
RAINY_DAY_MM = 1.0  # usual threshold for a "rainy day"

# European Central Bank reference rates, monthly averages.
ECB_URL = "https://data-api.ecb.europa.eu/service/data/EXR/M.JPY+USD+GBP+AUD+CAD+CHF+SEK+DKK+NZD.EUR.SP00.A"
FX_RAW_FILE = RAW_DIR / "ecb_exchange_rates.csv"
FX_CLEAN_FILE = PROCESSED_DIR / "exchange_rates.csv"
# Visitors compare prices with their own currency.
COUNTRY_CURRENCY = {
    "France": "eur_jpy",
    "United States": "usd_jpy",
    "United Kingdom": "gbp_jpy",
    "Australia": "aud_jpy",
    "Canada": "cad_jpy",
    "Germany": "eur_jpy",
    "Italy": "eur_jpy",
    "Spain": "eur_jpy",
    "Netherlands": "eur_jpy",
    "Belgium": "eur_jpy",
    "Finland": "eur_jpy",
    "Switzerland": "chf_jpy",
    "Sweden": "sek_jpy",
    "Denmark": "dkk_jpy",
    "New Zealand": "nzd_jpy",
}

# Holidays. Calendars are known in advance, so they also cover the forecast.
HOLIDAYS_CLEAN_FILE = PROCESSED_DIR / "holidays.csv"
# Country -> (country code, region used when public holidays vary by region).
HOLIDAY_COUNTRIES = {
    "France": ("FR", None),
    "United States": ("US", None),
    "United Kingdom": ("GB", "ENG"),
    "Australia": ("AU", "NSW"),
    "Canada": ("CA", "ON"),
}
FRANCE_SCHOOL_URL = (
    "https://data.education.gouv.fr/api/explore/v2.1/catalog/datasets/"
    "fr-en-calendrier-scolaire/exports/json"
)
FRANCE_SCHOOL_RAW_FILE = RAW_DIR / "france_school_calendar.json"
FRANCE_SCHOOL_START = "2017-10-01"  # the file only covers Corsica before
NSW_SCHOOL_URL = "https://education.nsw.gov.au/schooling/calendars"
NSW_HISTORY_PAGE = "future-and-past-nsw-term-and-vacation-dates"
NSW_SCHOOL_RAW_FILE = RAW_DIR / "nsw_school_calendar.html"
NSW_SCHOOL_START = "2016-02-01"  # first full month on the page

# --- Language groups ---------------------------------------------------------
# JNTO counts nationalities, not languages, so the forecast groups only hold
# countries where the link is clear. Canada is bilingual and stays on its own.
FORECAST_GROUPS = {
    "French-speaking": ["France"],
    "English-speaking": ["United States", "United Kingdom", "Australia"],
    "Canada (bilingual)": ["Canada"],
}

# Similar markets (far from Japan, high income). They are not forecast in the app:
# the model only learns from them, because five countries give few examples.
EXTRA_TRAINING_COUNTRIES = [
    "Germany", "Italy", "Spain", "Netherlands", "Belgium", "Finland", "Switzerland", "Sweden", "Denmark", "New Zealand",
]

# Used in the exploratory analysis only, not in the forecast.
ANALYSIS_ONLY_GROUPS = {
    "Partly French-speaking": ["Belgium", "Switzerland"],
    "Other English-speaking": ["Ireland", "New Zealand"],
}

# --- Features ----------------------------------------------------------------
HORIZON = 12  # months to forecast
# Closed borders: these months say nothing about normal travel, so they are
# hidden (treated as missing). The months before and after are kept.
COVID_START = "2020-01-01"
COVID_END = "2022-12-01"

# --- Forecast files read by the app ------------------------------------------
FORECAST_FILE = PROCESSED_DIR / "forecast.csv"
FORECAST_LOG_FILE = PROCESSED_DIR / "forecast_log.csv"  # every published forecast, never changed
SCORES_FILE = PROCESSED_DIR / "model_scores.csv"
CHECK_FILE = PROCESSED_DIR / "forecast_check.csv"  # final test, month by month
INPUT_TESTS_FILE = PROCESSED_DIR / "input_tests.csv"  # error with and without each new input

# One fixed colour per group, in every chart. The three are colour-blind safe.
GROUP_COLORS = {
    "French-speaking": "#1f4e9e",
    "English-speaking": "#2a9d8f",
    "Canada (bilingual)": "#8c2f55",
}

# --- Surveys: where visitors sleep, what they spend, what they do -------------
# Countries of the forecast groups, as written in the Tourism Agency files.
SURVEY_COUNTRIES = {
    "フランス": "France",
    "米国": "United States",
    "英国": "United Kingdom",
    "オーストラリア": "Australia",
    "カナダ": "Canada",
}
# Other spellings found in the older files.
SURVEY_SPELLINGS = {"アメリカ": "米国", "イギリス": "英国"}
# The files are listed on www.mlit.go.jp/kankocho/tokei_hakusyo/ (pages
# shukuhakutokei.html and gaikokujinshohidoko.html). Their names are plain
# numbers, so each new release must be added here by hand.
MLIT_FILE_URL = "https://www.mlit.go.jp/kankocho/content/{name}"

# Accommodation survey: nights by prefecture, nationality and month.
STAYS_YEAR_FILES = {
    2015: "002026815.xlsx",
    2016: "002026813.xlsx",
    2017: "002026811.xlsx",
    2018: "002026795.xlsx",
    2019: "002026792.xlsx",
    2020: "002026786.xlsx",
    2021: "002026777.xlsx",
    2022: "002026772.xlsx",
    2023: "002026766.xlsx",
    2024: "002026764.xlsx",
    2025: "002026762.xlsx",
}
# The survey changed in January 2026 (hotels sorted by rooms, no longer by
# employees): these months cannot be compared with the years before.
STAYS_MONTH_FILES = {
    "2026-01": "002026744.xlsx",
    "2026-02": "002026742.xlsx",
    "2026-03": "002026740.xlsx",
    "2026-04": "002026733.xlsx",
    "2026-05": "002026728.xlsx",
    "2026-06": "002026747.xlsx",
    "2026-07": "002028777.xlsx",
    "2026-08": "002048007.xlsx",
    "2026-09": "002048264.xlsx",
}
STAYS_FILE = PROCESSED_DIR / "nights_by_prefecture.csv"
REGIONAL_FORECAST_FILE = PROCESSED_DIR / "regional_forecast.csv"
REGIONAL_SCORES_FILE = PROCESSED_DIR / "regional_scores.csv"

# Consumption survey, full years. 2020 to 2022 are skipped (closed borders).
CONSUMPTION_FILES = {
    2019: "002020401.xls",
    2023: "002020300.xls",
    2024: "002022649.xls",
    2025: "002025515.xls",
}
SPENDING_FILE = PROCESSED_DIR / "spending_by_country.csv"
ACTIVITIES_FILE = PROCESSED_DIR / "activities_by_country.csv"

# Tokyo survey: individual answers, with age, areas visited and activities.
TOKYO_SURVEY_URL = "https://data.tourism.metro.tokyo.lg.jp/en/data/kunibetsu/files/kunibetsu-en.zip"
TOKYO_SURVEY_RAW_FILE = RAW_DIR / "tokyo_survey.zip"
TOKYO_SURVEY_YEARS = [2016, 2017, 2018, 2019, 2023, 2024, 2025]
TOKYO_SURVEY_FILE = PROCESSED_DIR / "tokyo_survey.csv"
