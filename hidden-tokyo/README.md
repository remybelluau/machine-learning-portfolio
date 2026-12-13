# Hidden Tokyo: areas with character that tours do not cover yet

**Work in progress.** Most guided tours of Tokyo go to the same places: Asakusa, Shibuya, Shinjuku, the Imperial Palace.
This project looks for areas around the stations of Tokyo that have what visitors enjoy (independent cafés, bookshops,
shrines, small parks, local shops) and few signs of tourism.

It does not predict fashion: it gives a transparent score, to choose which areas are worth a visit on foot.

## Steps

1. **Done:** count the places within 600 m of each of the 597 stations of Tokyo.
2. Build a score of character, with a few themes.
3. Add signs of interest (visitor survey, Wikipedia) and of competition (tours already sold).
4. Check the best areas on site.

## Run it

```bash
pip install -r requirements.txt
python src/download_osm.py
python src/count_places.py
```

## Limits

- OpenStreetMap is drawn by volunteers: a place that nobody has added does not exist in the table.
- Distances are as the crow flies, not walking distances.
- Chains are left out of cafés and bookshops: a brand, or a name found at least 4 times in Tokyo.
- The islands and the western mountains of Tokyo are not covered.

## Source

© [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, downloaded in December 2026. The table
`data/processed/stations.csv` is available under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/).
