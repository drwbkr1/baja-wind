# Will the winter study have enough training days?

**La Paz has little room for another gap at 16 UTC.** It matched three of the first nine days at that hour, even though its latest report was recent. If the six gaps persist, 17 of the remaining 19 dates must match. Three more missed dates there would put the station below the training requirement.

![Matched days by station and UTC hour. At 16 UTC La Paz matched 3 of 9 days and needs 17 of 19 remaining. San Quintín needs 12 at 23 UTC. The other four stations need 11 at every hour.](summary/fit_hours.svg)

## What was available by noon on December 30?

The [winter protocol](protocol.md) fixes four Monday issues for fitting. A station needs **20 matched days at each of eight UTC hours** from 16 through 23. A complete afternoon cannot replace a missing morning. Each of 28 dates contributes at most one match at a given station and hour. The study clock differs from the local daytime comfort window in the atlas.

The first two Monday forecasts arrived on December 21 at 08:00:15 UTC and December 28 at 10:44:04 UTC, both before the noon deadline. At the December 30, 2026 noon cutoff, the six stations had **420 of 432** possible matches for December 21–29. Eleven gaps were at La Paz, one at San Quintín. Each fell between earlier and later timestamps in at least one accepted file. The files cannot establish why the reports were absent. Later files can contain revisions.

The full fitting period has 1,344 station hours. Another 240 belonged to dates still ahead in the second forecast and 672 depended on the two January issues. None of those 912 count as a match or an observed gap. [Counts for all 48 combinations](summary/fit_hours.csv).

## What would losing a Monday cost?

We asked this question after seeing the gaps. The following **conditional scenarios** keep the existing matches and gaps fixed. Every other open date matches, except for a whole week in the second scenario. Either January 4 or January 11 gives the same counts. Losing one week takes La Paz from a possible 22 days at 16 UTC to 15. San Quintín would have exactly 20 at 23 UTC.

| Training scenario | Stations meeting the minimum | Pairs with local methods | Pairs with regional transfer | Pairs with all four methods |
|---|---:|---:|---:|---:|
| Both remaining forecasts arrive on time | 6 | 4 | 4 | 4 |
| One misses the deadline | 5 | 2 | 4 | 2 |

These are the four fixed station pairs within 200 km. At 100 km the corresponding four-method count falls from two to one. The distances describe station separation. They do not measure driving effort. [Both distances and scenarios](summary/fit_scenarios.csv).

Two southern pairs involve La Paz. Losing its own training history would prevent fitting its offset and typical hourly wind. The transfer comparison could still use the north to predict at La Paz. Two southern donors would remain for the north. An identity hold has different consequences because it also removes the held instrument as a target. The [protocol](protocol.md#timing-and-quality) governs exclusions.

Each comparison still needs an eligible test forecast and simultaneous observations. **No test outcome was read.** This check measures training coverage only. It does not establish sensor comparability, independent weather events, forecast accuracy or the value of relocating. We retained the original clock, minimum, stations and holdout.

## Reproduce the check

- With the public files, run `python -S -m unittest discover -s research -p test_fit_coverage.py`. The synthetic tests include missing weeks, tied reports, valid zero speeds, clock errors, later corrections, identity holds, corrupted inputs and the 19 versus 20 day boundary. [Rebuild the figure](fit_chart.py) with `python research/fit_chart.py`. [Try the Python exercise](learning.md#92-can-one-missing-hour-cost-a-station).
- With the private archive, run `python research/fit_coverage.py --verify` for this snapshot or `python research/fit_coverage.py` for the latest counts. [Operating instructions](operations.md#checking-winter-training-coverage) cover cutoffs, revisions and the private report. The study forecast inventory remains available separately through `python research/prospective.py`.
- The [audit](fit_coverage.py) verifies the frozen coordinates, grid cells, source hashes, request parameters, units, valid times and stored forecast rows. It rebuilds observations from accepted original responses and uses the same [revision logic](asof.py) as the benchmark. At this cutoff it used 42 station files, the roster and two forecast responses. A separate reading of the original CSV and forecast JSON reproduced every elapsed match and gap. We applied the availability patterns to constant synthetic winds and checked both missing-week scenarios against the [benchmark](benchmark.py).

Station reports from [SMN, CONAGUA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). Modified ECMWF IFS forecasts via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We counted forecast and observation availability. Individual measurements and forecasts remain private.
