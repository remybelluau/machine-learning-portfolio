"""Settings shared by every script: paths, area, kinds of places."""

from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_FILE = PROJECT_DIR / "data" / "raw" / "osm_tokyo.json"
SCORES_FILE = PROJECT_DIR / "data" / "processed" / "area_scores.csv"
STATIONS_FILE = PROJECT_DIR / "data" / "processed" / "stations.csv"

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
# Tokyo Metropolis only, without the islands and the western mountains.
BOX = "35.50,139.40,35.83,139.93"  # south, west, north, east

WALK_METRES = 600  # about 8 minutes on foot from the station
SAME_STATION_METRES = 800  # stations with the same name, closer than this, are one
CHAIN_SHOPS = 4  # a name found at least 4 times in Tokyo is a chain
WITHOUT_CHAINS = ["cafes", "bookshops", "fresh_food_shops", "sake_shops", "small_bars"]  # a chain says nothing about the character of an area

# Kind of place -> OpenStreetMap filters (one match is enough).
PLACES = {
    "cafes": ['["amenity"="cafe"]'],
    "bookshops": ['["shop"="books"]'],
    "shrines_temples": ['["amenity"="place_of_worship"]["religion"~"^(shinto|buddhist)$"]'],
    "parks_gardens": ['["leisure"~"^(park|garden)$"]["name"]'],
    "local_shops": [
        f'["shop"="{kind}"]'
        for kind in ("confectionery", "tea", "pottery", "craft", "antiques", "second_hand", "music", "art")
    ],
    "public_baths": ['["amenity"="public_bath"]'],
    "museums_galleries": ['["tourism"="museum"]', '["tourism"="gallery"]'],
    # Everyday life.
    "shopping_streets": ['["name"~"商店街|商店会|商栄会"]'],
    "fresh_food_shops": [f'["shop"="{kind}"]' for kind in ("greengrocer", "butcher", "seafood", "deli", "tofu", "rice")],
    "sake_shops": ['["shop"="alcohol"]'],
    "small_bars": ['["amenity"="pub"]', '["amenity"="bar"]'],
    # Signs that tourism is already there.
    "attractions": ['["tourism"="attraction"]'],
    "souvenir_shops": ['["shop"="gift"]'],
    "hotels": ['["tourism"="hotel"]', '["tourism"="hostel"]', '["tourism"="guest_house"]'],
}
STATIONS = ['["railway"="station"]["name"]']

# --- Score -------------------------------------------------------------------
# Theme -> kinds of places. Every theme has the same weight.
THEMES = {
    "street_life": ["shopping_streets", "fresh_food_shops"],
    "public_baths": ["public_baths"],
    "food_and_drink": ["cafes", "small_bars", "sake_shops"],
    "small_shops": ["local_shops", "bookshops"],
}
TOURISM = ["hotels", "attractions", "souvenir_shops"]
TOURISM_PENALTY = 0.5  # share of the tourism index taken away from the character index
SAME_AREA_METRES = 900  # only the best station is kept among close ones
RANDOM_STATE = 42
