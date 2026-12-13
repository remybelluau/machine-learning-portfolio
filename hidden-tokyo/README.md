# Hidden Tokyo: areas with character that tours do not cover yet

**Work in progress.** Most guided tours of Tokyo go to the same places: Asakusa, Shibuya, Shinjuku, the Imperial Palace.
This project looks for areas around the stations of Tokyo that have what visitors enjoy (independent cafés, bookshops,
shrines, small parks, local shops) and few signs of tourism.

It does not predict fashion: it gives a transparent score, to choose which areas are worth a visit on foot.

## Why everyday life

In the 2025 national survey, visitors want less shopping on their next trip (French: 91% did it, 52% want it again). About
half of French and American visitors want to experience everyday life in Japan. So the score looks for signs of local life:
shopping streets, fresh food shops, public baths, independent cafés and bars, small shops.

## Method

1. Count the places within 600 m of each of the 597 stations of Tokyo, without the chains.
2. Turn the counts into four themes of equal weight, then take away points where hotels, attractions or souvenir shops are
   already numerous.
3. Group the stations closer than 900 m, and keep the best one.
4. **Test the choices.** The weights are an opinion, so the ranking is computed 1,000 times with other weights, penalties
   and walking distances. `stability` is the share of these versions where the area stays in the first 30.

## First result

13 of the first 30 areas stay in the first 30 in at least 80% of the versions: Zoshiki, Ogikubo, Ookayama, Kumanomae,
Kagurazaka, Asagaya, Koiwa, Koenji, Ochiai, Kanamachi, Hirai, Wakabayashi and Keisei Tateishi. The rest of the order should
not be taken literally. The full table is in `data/processed/area_scores.csv`.

Kagurazaka and Koenji are already known to many travellers: the map does not see that. The next step is to count the tours
already sold in each area, then to check the best ones on foot.

## Run it

```bash
pip install -r requirements.txt
python src/download_osm.py
python src/count_places.py
python src/score_areas.py
```

## Limits

- The score says where to look, not what will become fashionable: nothing here has been checked against real bookings.
- OpenStreetMap is drawn by volunteers: a place that nobody has added does not exist in the table, and a closed one may stay.
- Few hotels does not mean few visitors.
- Distances are as the crow flies. The islands and the western mountains of Tokyo are not covered.
- Chains are a brand, or a name found at least 4 times in Tokyo.

## Source

© [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, downloaded in December 2026. The tables of
`data/processed` are available under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/).
