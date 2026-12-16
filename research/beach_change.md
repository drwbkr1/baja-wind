# Did three more beaches fill a gap?

**Coverage audit · 16 December 2026 UTC.** The two existing northern Gulf searches each gained a paid alternative on a different forecast point within 25 km. The added free lead helped two searches farther south at 100 km. Both already had a free alternative there.

[Explore in Python](learning.md#57-which-searches-gained-a-first-alternative) · [Search counts](summary/beach_change.csv) · [Road counts](summary/pin_roads.csv) · [Field guide](operations.md#finding-beach-camps)

## Keep the start fixed

We ran each search twice around the same 27 candidate camps. A **different point** means a qualifying beach has a returned forecast coordinate different from the starting camp's. A **choice between beaches** requires at least two forecast points among matching beaches. A paid starting camp can have a single free option on another point and pass only the first test.

| Beach filter | Direct radius | Starts with a different point, before → after | Starts with a choice between beaches, before → after | Starts gaining points |
|---|---:|---:|---:|---:|
| Free | 25 km | 11 → 11 | 7 → 7 | 1 |
| All fees | 25 km | 14 → 16 | 13 → 15 | 3 |
| Free | 100 km | 22 → 22 | 17 → 17 | 2 |
| All fees | 100 km | 26 → 26 | 25 → 25 | 4 |

**Using all 30 current starts**, 23 have a different free beach forecast point within 100 km. All seven gaps are in the northern state. None of its four Gulf starts has such a match. Widening to 150 km finds a different point for every start, sometimes on another coast. These are straight-line searches. Check the actual journey, access and expected gain before planning a move. Paid options stay outside a free search.

## How much do the local maps tell us?

| Pins | Road within 250 m | Only tracks within 250 m | Neither shown |
|---|---:|---:|---:|
| All 60 | 41 | 4 | 15 |
| 30 planning candidates | 19 | 3 | 8 |
| 25 beach candidates | 14 | 3 | 8 |
| 16 free beach leads | 6 | 3 | 7 |

Fifteen of the 16 free leads have area pins. A small shift in the assumed overnight location could change a row's category. Open [Local roads](operations.md#roads-near-a-camp) for the approach and read the access notes. The warning flags missing information on the displayed map. A visible line cannot establish a van entrance, a connected route, permission or surface conditions today.

The radius equals one ruler on the 1 km view and stays fixed when zooming out. We measure to the closest point along each segment of the simplified local map, including endpoints. Shorelines and zero-length segments are ignored. Any mapped non-track road within the radius takes precedence regardless of surface. We compared the browser calculation with an independent integer calculation on all 60 maps.

## Reproduce the comparison

The [audit](beach_change.py) uses private roster copies and verified forecast receipts from the **15 December 2026 12 UTC** initialization. It verifies all original records and their hourly series match and checks that the three additions contribute three distinct new points. The expanded roster has 60 rounded requests and 49 returned points. Different grid coordinates can still experience similar weather. This audit measures geographic coverage only.

The [earlier nearby study](nearby.md) froze 14 free beach leads. An intervening review had already brought the count to 15 before these additions. We preserved the earlier comparison. The new roster contains 16 free leads, eight paid beach camps and one beach camp with an unknown fee. Each new pin is approximate and requires local confirmation.

The region column filters starting camps only. Both coasts and both states can supply matches. Each radius includes its boundary and counts a qualifying center. The search includes area pins and excludes hosts, holds and short stops. Columns ending in `before` or `after` and `more_points` use the original starts. The `current_` columns include new starts. Groups overlap.

With the private snapshots, original receipts, regional roads and local map cache available, run from the project root with Python and Node installed.

```text
python -S research/beach_change.py --verify
```

The public package includes synthetic tests and grouped counts. Forecasts derived from ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, via [OpenStreetMap France](https://download.openstreetmap.fr/).
