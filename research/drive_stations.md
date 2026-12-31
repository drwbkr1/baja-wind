# Could we tell whether moving helped?

**Stage 133 · 31 December 2026 UTC · Exploratory study of station coverage**

Suppose we leave camp on the promise of calmer afternoons. We can
measure the wind where we arrive. How windy did it get back where
we started?

**None of 13 routes had two separate station groups within 10 km of
the respective camps.** On the only route with both pins near a
station, the nearest station was the same one twice. Even searching
all 33 stations for another pairing yielded zero at that radius.

![Nearest stations in separate groups covered zero routes at 10 km, two at 25 km and seven at 50 km.](summary/drive_stations.svg)

[Design](drive_stations_design.md) · [Distances](summary/drive_stations_distance.csv) ·
[Forecasts and exposure](summary/drive_stations_moves.csv) · [Timing](summary/drive_stations_timing.csv) ·
[Python exercise](learning.md#133-can-one-station-count-twice)

## Where one meter could help

On seven routes just one camp had a station within 10 km. **It
was always the destination.** These seven routes account for 64 of
the 86 distinct route, issue and date combinations. In 44 of those
64, changing the wind by 1 mph at each camp reduced the expected
benefit enough to rule out the move in at least one road test.

A meter riding in the van would end up beside the better covered
end. To test the benefit of leaving, a second observer or a fixed
instrument would need to keep measuring at the original camp.
Even then, check how well the destination station represents the
overnight spot before using it as a reference.

The [follow-up](drive_stations_field.md) was chosen after seeing
those seven routes. They depend on just two destination stations.

* **Three routes** shared a station on the destination's forecast
  point. It matched 96 of 120 scheduled hours. Three entire study
  days lacked a usable daytime report in the archive. The gap might
  reflect data collection or reporting. It cannot establish downtime.
* **Four routes** shared the second station. It passed the timing
  requirement on all 15 days but used a different forecast point.
  The shoreline comparison also flagged 151 of 1,598 classifiable
  daytime hours at this end, counting each forecast window once.

No route passed both screens. The best next field check is to test
the first station against a meter at the actual overnight spot and
check reporting continuity over a fresh period. That could establish
a useful reference for three routes. A full travel comparison would
still need simultaneous observations back at the starting camp.
[Field screening counts](summary/drive_stations_field.csv)

## Which moves needed better evidence?

Of 181 five-day proposals in the [road replay](road_gaps.md), 139 fit
the original wind limit in all four map tests. The free and beach
searches can return the same trip. Removing those repeats leaves 86
windows across 16 issues, 13 directed routes and 14 camps. None of
the 13 routes is the reverse of another. Twelve have at least one
area pin. A map fit says nothing about permission, a real entrance
or the time needed to reach it.

Keep each trip fixed. Make wind and gusts 1 mph calmer at the start
and 1 mph stronger at the destination. Even allowing setup by 9 AM,
104 of 139 proposals lose the wind comparison at the direct distance.
Five more exceed at least one map test under the reduced wind limit.
These 109 appearances represent 65 distinct windows and include all
13 routes. The other 30 appearances span five of the same routes.
This is a sensitivity example. It gives no probability of a reversal.

## Matching the weather to the pin

All 13 routes connect camps on different forecast points. For only
three routes did one nearest station share its camp's point. Even
without a distance limit, no pairing in the full inventory matched
both camps' points. We checked the returned coordinates on each
original initialization. All points stayed fixed across the issues.
Sharing a model point does not establish equivalent exposure.
Separate points do not establish independent weather.

We measured distance to the listed pin and grouped stations connected
by a shared point or by gaps of 10 km or less, including chains.
The figure uses the nearest station for each camp. Trying every
assignment raised coverage at 50 km from seven to eight routes in
separate groups. The remaining 42 proposals outside the primary
sample spanned 15 routes. None had a station within 10 km of both
ends. The two samples can share routes.

For every daylight forecast hour from 9 AM through 4 PM local, we
looked upwind from both the camp and the nearest station using the
camp forecast direction. We compared the proportion of sampled
points over water along three rays out to 10 km. At least 75% water
at one location against at most 25% at the other flagged **1,917
of 11,114** classifiable comparisons. Six of 11,120 had no usable
bearing. Twelve routes had a flag. Eleven had at least eight flags
in one five-day forecast at one end. This count includes repeated
searches and overlapping dates. It measures a geographic mismatch,
without measuring wind speed error, terrain shelter or gust exposure.

## Timing on earlier dates

None of the five-day travel windows ended before the observation
cutoff. We examined historical reporting opportunities separately,
using the same [18 stations, 91 receipts and clock rules](meter_networks.md)
as the earlier timing study. Nearest stations can differ from the
full inventory and from the live atlas, which checks recent reports.
The observation receipts all predate December 21 at 00 UTC. We used
only availability and report minutes on December 1–5, 8–12 and 15–19.
No historical report was assigned to a proposed travel date.

| Radius | Routes in separate groups | Distinct station pairs | Hours within five minutes | Five-day blocks meeting coverage |
| --- | ---: | ---: | ---: | ---: |
| 10 km | 0 | 0 | — | — |
| 25 km | 2 | 2 | 151 / 240 | 3 / 6 |
| 50 km | 7 | 4 | 724 / 840 | 18 / 21 |

Each block needs six paired reports on **every day**. At 50 km,
requiring identical printed minutes left 697 hours and the same 18
blocks. Allowing any shared minute within the hour gave 710 hours.
Repeated use of one station pair counts once per route in these
totals. Clock agreement cannot resolve different averaging intervals
or sensor heights.

These results support keeping station readings as context. No
scores, warnings, saved decisions or models changed. No winter
evaluation outcomes or reserved station observations entered the study.

## Reproduction

Run these checks from a public checkout. Only the grouped results
are needed.

```sh
python -S -m unittest discover -s research -p test_drive_stations.py
python -S research/drive_stations_chart.py --verify
```

With the original authorized inputs, Node and the [geography
environment](exposure.md), run
`python research/drive_stations.py --verify`. The [driver](drive_stations.py)
replays the opening decisions and four map tests, checks the catalog,
holds and same-issue points for all 19 openings, verifies the archived
receipts and recomputes shoreline profiles offline. The separate
`--save` option records the full replay locally. The public tables
retain only counts. The two inventories and the sensitivity subsets
overlap. Never add them together.

Fuente: INEGI, Red Nacional de Caminos 2026. [Road assumptions](rnc.md#sources-and-checks).
Modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
[SMN, CONAGUA, SEMAR and IEM station sources](station_screen.md) and
[GSHHG shoreline credits](exposure.md#data-credits-and-spatial-conventions).
