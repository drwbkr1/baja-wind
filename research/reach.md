# How far is a nearby beach by road?

**A 100 km search produced 25 proposed moves to free beaches. The stricter map test put 21 beyond 100 km by road.** Of those 21, 19 still met the planner's Daytime requirement. The other two fell short. Three more moves stayed within both limits. One drive lacked a matched endpoint.

The [search radius](operations.md#compare-road-surfaces) measures a straight line between pins. The wind cutoff asks how much driving the predicted improvement could justify. A driver might want a shorter trip even when the forecast gain could cover the longer one.

## What changes with the road assumptions?

The [design](reach_design.md) reuses the [parking replay](parking.md) before any parking exclusions. For each of 16 original weather receipts we compared 32 eligible starts, the next five complete local dates, either direction, default comfort and a 100 km direct radius. We repeated the 512 searches allowing all beach fees. Many of the same forecasts, dates, destinations and drives recur. The two filters overlap.

| Beach filter | Same or opposite coast | Moves | Distinct drives | Within both | Over radius only | Over cutoff only | Over both | Missing |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Free | Same | 5 | 3 | 3 | 1 | 0 | 0 | 1 |
| Free | Opposite | 20 | 5 | 0 | 18 | 0 | 2 | 0 |
| All fees | Same | 18 | 9 | 12 | 2 | 1 | 1 | 2 |
| All fees | Opposite | 21 | 5 | 0 | 18 | 0 | 3 | 0 |

These are the 1 km endpoint tests with unpaved rural roads restricted to the approaches. Six distinct free beach drives account for the 21 selections over 100 km. The two failures on distance repeat a single [opposite-coast trip](crossing.md). With all fees allowed, one same-coast selection passed the 100 km test yet exceeded the much smaller cutoff justified by the wind gain.

Allowing more unpaved roads brought the two free beach failures back within the wind cutoff. Increasing the endpoint radius to 3 km with the original surface rule supplied the missing free comparison, which passed. The two missing all-fee comparisons gained a distance at 3 km. One passed and one fell short. Rounding up instead of down changed no distance classifications. Accounting for setup by noon caused no further losses among moves that passed at the tested lengths. A noon setup was an assumption. We did not observe travel time or wind at the camps.

## A free beach and its paid backup

The [specific comparison](parking.md) first looked shorter for the free camp by direct distance. The order reversed when we limited unpaved rural roads to the approaches. With broader road access the free camp looked closer again. Both endpoint assumptions gave the same reversal. Each candidate passed the cutoff and the noon setup check in every scenario during this example. The paid replacement is an extra trial outside the table. It requires an explicit choice in the atlas.

The operator's own directions describe two different approaches to the paid park. The operator's reference distance starts from a city, and the free area has multiple possible parking spots. We lack observed one-way distances between verified entrances. The map comparisons cannot identify which entrance to use, whether either road is open, or whether a van can stay there.

## Verification and reuse

The [national graph](rnc.md#how-the-comparison-works) uses the frozen 2026 road archive. The existing 174 directed crossings and 194 additional directed pairs partition the eligible pairs within 300 km. All 32 eligible starts are coastal in this roster. The second file also handles future inland pairs. An independent reverse search over a larger extent reproduced all 1,472 scenarios, including missing states. The 1 mm agreement tolerance checks the code only.

The broader test admits unpaved roads. The restricted test admits unpaved rural links only when each entire link is within 15 km of either camp. Both respect mapped one-way directions and omit turn restrictions. Endpoints can be anywhere on a qualifying road vertex inside a given pin radius. That can give a partial distance shorter than the straight line. A missing endpoint differs from two matched ends without a connection. Both remain unknown.

The [planner](reach_study.js) repeated the exact selected drives with the map kilometres rounded down, then with setup by noon. Each input was at least the planner's minimum road distance. [Python](reach_study.py) reconstructed the original rankings from hourly forecasts, checked both map files and independently evaluated the 508 distance and setup trials, including eight for the paid backup. No travel inputs passed into real decisions.

With the frozen private records run `python research/reach_study.py --verify`. Add `--save` to preserve the evidence in the private experiments folder. The [offline instructions](operations.md#compare-road-surfaces) cover rebuilding and checking both national map files. Fuente: [INEGI, Red Nacional de Caminos 2026](https://www.inegi.org.mx/programas/rnc/#descargas). Baja Wind calculated these scenarios.

In the [grouped results](summary/reach.csv), `beach` restricts the comparison to free beaches. `beach_all` includes all fees. `other` groups the trips outside the opposite-coast layer. `local` applies the rural surface restriction and `motor` allows broader access. The two single-limit columns exclude moves that exceeded both limits. `beyond` counts all moves exceeding 100 km. A missing drive contributes to neither pass count. [Try the Python exercise](learning.md#74-which-limit-did-the-drive-exceed).
