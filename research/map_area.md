# Can I see a wind pick where I'm looking?

On a phone at 8× zoom with **Free beach camps** selected, 25 of 32 views had all three peninsula-wide picks off-screen. In **17** of those views, there was a qualifying camp on the map. In the other **eight**, there was no matching camp to rank.

[Search this area](operations.md#searching-the-map-view) ranks just the locations inside the map. The list can show two camps and the map only one number when they share a forecast point. Pan to explore, then search again when you want to change the comparison.

## How often was a local choice missing from the cards?

Each row uses the same 32 map centers. The three middle columns split the views by the number of distinct qualifying forecast points. The last column counts views where the search can bring a local option onto the cards even though all three broad picks were outside.

| Fee filter | Zoom | Screen | No point | One point | Two or more | All broad picks outside, local option inside |
|---|---:|---|---:|---:|---:|---:|
| All | 4× | Phone | 0 | 0 | 32 | 25 |
| All | 4× | Desktop | 0 | 0 | 32 | 25 |
| All | 8× | Phone | 0 | 1 | 31 | 25 |
| All | 8× | Desktop | 0 | 1 | 31 | 25 |
| Free beaches | 4× | Phone | 3 | 2 | 27 | 22 |
| Free beaches | 4× | Desktop | 0 | 1 | 31 | 25 |
| Free beaches | 8× | Phone | 8 | 7 | 17 | 17 |
| Free beaches | 8× | Desktop | 7 | 7 | 18 | 18 |

Screen shape mattered. With all fees at 8×, **six of 32** centers had different first choices across devices. Both screens used the same forecast and scoring rules. The wider map included different camps. Once you choose an area, resizing the window keeps its original geographic bounds. A fresh search uses the new view.

A map rectangle gives no driving limit. Use [Near a camp](operations.md#searching-near-a-camp) for a repeatable distance from a particular location and the [planner](operations.md#stable-relocation-plans) to compare a drive with staying. The map search leaves those decision rules unchanged.

## How to check the result

We [specified the comparison](map_area_design.md) after noticing an example in the north. The 256 views overlap and use one forecast. The counts describe map behavior only. A matching pin cannot establish a good route, free overnight access, forecast accuracy or the value of moving.

- The private atlas used the December 31, 2026 00 UTC IFS issue at its original receipt time. We used the default Daytime score for January 1–5. Each eligible current camp served as a map center even when excluded by the fee setting. No home, radius or guide filter was selected.
- The [browser check](check_map_area.js) used 390 × 850 and 1366 × 850 CSS pixels. It read each pin's screen position before applying the filter, then compared the rendered pins and list with that set. It checked each numbered card against the existing shortlist for that set. A separate Python calculation used the measured map dimensions, pin coordinates and hourly wind and gust arrays to reproduce all 256 counts of qualifying points, broad cards in view and local first choices.
- With the public [summary](summary/map_area.csv), try the [Python exercise](learning.md#109-what-can-a-map-search-recover). The last two fields compare screens at matching centers and repeat on both rows. Count each pair once.
- With the original private build, run `node research/check_map_area.js --verify` using Playwright Core and Chromium. Add `--save` to keep a private copy of that build and its individual cases under `data/experiments/map-area-v1`. To replay a saved copy later, supply `--page=` followed by the file's SHA-256 stem. The script checks that digest before opening the page. For other complete builds, run `node research/check_map_area.js` for the interaction tests alone.

Modified ECMWF IFS forecasts via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Only grouped counts are public.
