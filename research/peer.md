# Can a nearby beach offer a different wind forecast?

Two free beach leads about 6 km apart appeared in one search. The atlas ranked one first for wind and offered to watch the other, where the camper was staying. The service returned **identical winds for both**. There was no separate forecast to support a drive between them.

The [atlas](operations.md#other-camps-with-the-same-forecast) now marks a pick matching the current camp's hourly forecast. Expand the camp to compare water upwind of the two pins. The model gives them the same wind. A map can show geographic differences without establishing how much shelter either place offers.

## How often did this happen?

In the five-day [map study](map_area.md) forecast, 32 camps qualified as origins. They occupied 29 returned points. Of 496 possible unordered pairs, three shared a point. All three also matched through every hour of January 1–5 on time, wind speed, gust and direction.

Using **Free beach camps** and 100 km straight-line, the planner skipped a camp sharing the home forecast point for six origins. Nine of the 32 origins had no comparable alternative. Two of those nine still had a shared-point match. A watch keeps the original camp under review. It does not establish that staying has better wind.

## Why the distance upwind matters

For each pair, look toward the forecast wind source at each pin from 9 AM through 4 PM local. At each distance count the share of samples over ocean on three rays spaced 7.5° apart, sampled every 250 m. A **strong contrast** requires at least 75% ocean samples at one pin and at most 25% at the other.

| Geographic comparison | Daytime hours with a strong contrast, out of 120 | Sectors with a strong contrast, out of 48 |
|---|---:|---:|
| First 1 km, GSHHG | 27 | 2 |
| First 5 km, GSHHG | 3 | 4 |
| Full 10 km, GSHHG | 15 | 5 |
| Full 10 km, OpenStreetMap | 15 | 6 |
| Full 10 km, both maps favor the same side for water share | 15 | 5 |

**None of the 27 first-kilometer contrasts coincided with the 15 long-range contrasts.** Two pairs contributed the short-range cases. The third accounted for all 15 long-range cases. This difference also holds comparing GSHHG alone across distances. A headland or a bay can affect how much water lies close to a pin, and more distant water can lie beyond land.

All 120 pair-hours had usable forecast directions. Of those, 46 lay between the model steps used in the [atlas timing check](operations.md#hours-between-model-steps). These contributed 16 of the 27 short-range contrasts and none of the long-range ones. The remaining 74 hours accounted for the other 11 short-range and all 15 long-range cases. These counts reuse the same pins, forecasts and sectors.

The right column gives each of 16 wind directions equal weight once per pair. At 10 km, one pair switched which pin had more mapped water across directions. The shared forecast never sampled strong differences in both directions within that pair. The two maps also disagreed on the strong contrast classification in one of the 48 cases.

## What this means at camp

Both maps placed all six pins on land, but five pins represent approximate areas. A small position change can matter near the water. The first kilometer has only 12 samples per pin and direction, compared with 120 over 10 km. The second map supplies only 10 km totals. Neither map measures a windbreak, local gusts or conditions at the actual parking space. A small water contrast can also coexist with different winds.

This is an exploratory map comparison from one issue, with **no campsite wind measurements**. The [La Paz instrument comparison](shared_cell.md) studied differences between two reported wind speeds within a shared forecast point. It cannot tell us which beach to choose. We kept the original comfort scores and move rules. A useful field test would collect simultaneous measurements at both parking locations and repeat them under different forecast wind directions.

## Reproduction

- [Design](peer_design.md) · [Origin and pair counts](summary/peer_camps.csv) · [Water counts](summary/peer_water.csv) · [Python exercise](learning.md#110-do-the-same-hours-stand-out).
- The [analysis](peer.py) checks the December 31, 2026 00 UTC cached IFS response and the fixed roster, coordinates, returned points and two shoreline layers against the input fingerprint. Python checks all 120 hours per pair, then uses the common daytime forecast direction rounded to the nearest of 16 sectors. The [JavaScript check](check_peers.js) independently rebuilds coverage and calls the operational planner for all eligible origins. The original saved map study page also reproduced all pair, hour and sector classifications in a separate check.
- Run `python -S -m unittest discover -s research -p test_peer.py` and `node --test research/test_wind.js` with public inputs. With the original private inputs and Node on the path, run `python -S research/peer.py --verify`. Add `--save` to preserve a private report under `data/experiments/peer-v1`. A missing profile or changed input stops the study. The atlas can still show shared forecasts without shoreline layers.
- Modified ECMWF IFS forecasts via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). GSHHG 2.3.7 by Paul Wessel and Walter H. F. Smith, LGPL v3. [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, via OpenStreetMap France. See the [shoreline comparison](shore_pair.md) for map preparation and limitations.
