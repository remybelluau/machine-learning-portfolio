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

# --- Language groups ---------------------------------------------------------
# JNTO counts nationalities, not languages, so the forecast groups only hold
# countries where the link is clear. Canada is bilingual and stays on its own.
FORECAST_GROUPS = {
    "French-speaking": ["France"],
    "English-speaking": ["United States", "United Kingdom", "Australia"],
    "Canada (bilingual)": ["Canada"],
}

# Used in the exploratory analysis only, not in the forecast.
ANALYSIS_ONLY_GROUPS = {
    "Partly French-speaking": ["Belgium", "Switzerland"],
    "Other English-speaking": ["Ireland", "New Zealand"],
}
