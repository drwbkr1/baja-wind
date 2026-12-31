# Where did the morning reports go?

La Paz matched **65 of 80** target hours over December 21–30. That total hides a problem for the [winter benchmark](protocol.md). The station matched only **three of ten** days at 16 UTC, the first hour we check. All ten dates matched at each hour from 20 through 23 UTC.

The 15 missing hours fall in **seven breaks between reports**. On December 27 and 30, for example, one break each day covered 16, 17, 18 and 19 UTC. The original station files have reports on either side. No first-minute observation was discarded by the speed or timing checks.

![La Paz had seven missing mornings in ten days. The first hour matched on December 22, 23 and 28. All ten days matched at 20 through 23 UTC.](summary/fit_lapaz.svg)

[Daily calendar](summary/fit_lapaz.csv) · [Six-station counts](summary/fit_gaps.csv) · [Python exercise](learning.md#108-can-a-recent-station-miss-the-morning)

## What did the downloads contain?

We froze the evidence at **December 31, 2026, 00:10 UTC**. The [previous audit](fit_coverage.md) had already identified the shortfall. We wrote down the [diagnostic questions](fit_gaps_design.md) before inspecting neighboring timestamps. The snapshot contains eight accepted downloads per station, two eligible forecast issues and the station roster.

| Station | Matched out of 80 | Missing inside a file | Distinct breaks covering those hours | Awaiting later reports |
|---|---:|---:|---:|---:|
| La Paz | 65 | 15 | 7 | 0 |
| San Quintín | 77 | 1 | 1 | 2 |
| Cabo Pulmo | 79 | 0 | 0 | 1 |
| Playas Rosarito | 79 | 0 | 0 | 1 |
| San Felipe | 80 | 0 | 0 | 0 |
| Todos Santos EMA | 79 | 0 | 0 | 1 |
| **Total** | **459** | **16** | **8** | **5** |

- **Missing inside a file** means at least one accepted download for that station contained timestamps before and after the target minute. The closest reports across all files were over an hour apart for all 16 gaps. None had reports within ten minutes on both sides. We kept the first-minute rule and substituted no nearby readings.
- **Repeated evidence** came from overlapping files. Eleven of the 15 missing La Paz hours lay inside files received on multiple dates. San Quintín's single gap at 23 UTC on December 23 lay in a 70-minute break seen on five receipt dates. Counting downloads would overstate the number of distinct events. No two stations had gaps at the same target hour.
- **Awaiting** means the archive had no later report yet for that station. The five open hours remain separate. No missing target minute appeared in a later file after an earlier file spanned it by this cutoff.

After tracing the gaps, we also checked the full UTC dates for breaks longer than an hour between consecutive reports on the same date. La Paz had one every day, ranging from 7 h 50 min to 13 h 10 min, rounded to the nearest minute. Three ended in time for all eight target hours. Playas Rosarito had one such break outside the targets. This supplementary check uses timestamps regardless of speed availability and omits breaks across midnight.

These files locate the gaps in the reporting history. They cannot identify the cause, establish that the sensor went offline or prove the collection schedule ran as planned. In the atlas, the age of the last station report answers a different question from coverage at a particular hour.

## How much room remains?

The minimum is 20 matched days **at every hour**. At 16 UTC La Paz needs **17 of 18** remaining dates if previous gaps persist. Keep existing matches and gaps fixed and assume all other open hours match, including eligible forecasts for both January weeks.

| Additional misses at 16 UTC in La Paz | Maximum days at that hour | Pairs with all four methods within 100 km | Within 200 km | Pairs with regional transfer within 200 km |
|---|---:|---:|---:|---:|
| 0 | 21 | 2 of 2 | 4 of 4 | 4 of 4 |
| 1 | 20 | 2 of 2 | 4 of 4 | 4 of 4 |
| 2 | 19 | 1 of 2 | 2 of 4 | 4 of 4 |

At 19, the station offset and hourly mean would be unavailable for La Paz. Both comparisons involving it would lose those methods, one with Todos Santos EMA (77 km) and one with Cabo Pulmo (119 km). Regional transfer could still use northern stations for La Paz and two remaining southern stations for the north. These distances are straight-line station separations.

**Keep fitting eligibility open.** The source and matching checks passed for this snapshot. Later reports may fill gaps or revise earlier values before January 25 at 00 UTC. Each eventual comparison also needs an eligible test forecast and simultaneous observations. We left the winter test sealed and made no change to the benchmark, campsite scores or relocation rules.

## Reproduce and follow up

1. With the public files, run `python -S -m unittest discover -s research -p test_fit_gaps.py` and `python -S research/fit_gaps_chart.py`. Tests use synthetic records to check receipt timing, corrections, conflicts, rejected inputs and isolation from test data. The three scenarios also run through the [benchmark](benchmark.py) with constant synthetic winds.
2. With the private archive, run `python -S research/fit_gaps.py --verify`. The [diagnostic](fit_gaps.py) reuses the [training audit](fit_coverage.py) for the fixed roster, forecast cells, units, source digests, receipt times and training labels. A second CSV reader checked first-minute availability against those labels. A separate query of the stored station readings agreed on presence or absence of a usable speed for all 480 targets in this snapshot.
3. Run `python -S research/fit_gaps.py` after later station downloads to [trace these same 16 gaps](operations.md#tracing-gaps-in-winter-training). Check especially whether the next longer request spans each gap, contains the timestamp and supplies a qualifying speed. Each is a separate question.

Station reports from [SMN, CONAGUA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). Modified ECMWF IFS forecasts via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The public tables describe availability. Individual measurements, forecasts and download records stay private.
