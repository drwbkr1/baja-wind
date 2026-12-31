# When would a delay and stronger wind change the drive?

**Stage 130 · December 31, 2026 UTC · Separate campsite and station replays**

A beach search offered 14 extra comfortable hours with noon setup and
12 with 3 PM setup. Adding 2 mph to the forecast wind and gusts at the
destination left **six hours at noon but only four by 3 PM**. For a
five-day stay, the planner requires at least five extra hours. The last
setup that worked was **1 PM**.

The [wind examples](operations.md#what-if-the-wind-is-off-by-2-mph)
now show each cutoff. Use it to check your drive time. The examples
leave the issued decision, ranking and review schedule alone.

[Design](setup_wind_design.md) · [Atlas counts](summary/setup_wind_atlas.csv) ·
[Station counts](summary/setup_wind_stations.csv) ·
[Python exercise](learning.md#130-should-we-skip-the-drive)

## How often did both changes matter?

We held the destination, dates, distance and comfort settings fixed.
A combined failure means the drive passes with the wind change at
noon and with the original forecast at 3 PM. It falls short only with
the wind change **and** the delay. Here we change the destination
wind and gusts by 2 mph for every hour.

| Alternatives and departure | Proposals before setup | Pass at noon | Wind alone rules it out | Delay alone rules it out | Either would suffice | Only together | Still passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Free, first day | 31 | 31 | 26 | 0 | 0 | 0 | 5 |
| Free, second day | 40 | 38 | 26 | 0 | 1 | 0 | 11 |
| Any beach, first day | 47 | 46 | 34 | 0 | 2 | 1 | 9 |
| Any beach, second day | 63 | 59 | 38 | 0 | 3 | 1 | 17 |

The last five columns partition the noon proposals. The two combined
failures involved **one route on different dates**. For the search
with second-day departure the limit was 2 PM. Neither making home 2 mph calmer nor
splitting the change between camps gave a combined failure for this
three-hour delay. With a delay of just one hour, the split change
did produce one combined failure. A longer delay can cause the original
forecast to fail on its own, removing the drive from this category.

Across 2,432 searches the planner suggested 181 moves before setup
checks, covering 21 distinct ordered routes. The original forecast
required setup before 5 PM in 16 proposals. At least one alternate
wind example had a deadline in four proposals. One belongs to both
groups, leaving **19** with a deadline in any row. Most examples
either passed even after losing the whole first day or failed another
test regardless of setup.

This uses the first issues from the [earlier five-day study](gain_hours.md).
There were 19 available opening forecasts from 28 scheduled starts,
32 eligible origins, two filters and two departure dates. Searches
overlap and nearby camps can share weather. These are simulated
choices with a 100 km straight-line radius. They tell us when timing
matters to the software. They cannot tell us the wind a camper experienced.

## Would skipping those moves have helped?

We used [four pairs of weather stations](drive_update.md) to examine
the consequences. Take Tuesday's forecast and make it 1 mph calmer
here and 1 mph windier there. Under a noon to 3 PM delay, two proposed
drives failed only with both changes.

- From La Paz to Todos Santos on November 10, the scheduled reports
  favored staying by 93 readings, equivalent to **15½ calm hours**.
- From Cabo Pulmo to Todos Santos on November 24, they favored driving
  by 114 readings, equivalent to **19 calm hours**.

Skipping both would have cost 3½ equivalent hours in total, or 5¼
minutes per start across all 40 starts. With a delay to 1 PM the
second drive still passed. Skipping only the first saved 13½ hours
at that earlier setup, or 20¼ minutes per start. The setup time also
changes which reports we count at the destination.

![The result of skipping a move sometimes changed sign with the length of the delay. Each row compares the same 40 starting decisions.](summary/setup_wind.svg)

For the 2 mph increase at the destination, skipping all three combined
failures under Monday's forecast cost 0.29–0.41 hours per start. Under
Tuesday's forecast, skipping the one combined failure saved 0.22–0.27
hours per start. One repeated route can determine the direction of
the result. This evidence is too limited to justify canceling a drive
automatically.

## What the tests use

**Atlas.** Recalculate the full Daytime and General scores, hourly
counts, consistency and distance checks, including gusts. Keep only
whole 9 AM to 5 PM local hours scoring at least 80 after setup. If the
destination falls short on any full-day test, earlier setup cannot fix
that. Otherwise each lost comfortable hour spends one hour of the
margin above five. In the table an exact deadline is the last setup
before 5 PM that passes. A plan ready at that hour still qualifies.

**Stations.** Use the raw IFS speed threshold of 9 mph or less at each
station. Compare four pairs in both directions across five Monday
issues beginning November 9 through December 7, 2026 and their Tuesday
updates. The first three hours at the destination are unavailable
with noon setup. A move needs five additional qualifying hours over
staying. Six qualifying ten-minute reports count as an equivalent
hour. For each delay we compare staying with moving at that later
setup. Combine the signed contributions of shared missing reports
before bounding their effect. Intervals describe missing data alone.

The station study excludes gusts, distance, real travel times and
subjective comfort. Its forecasts were acquired retrospectively.
The late December 14 pair remains excluded. No winter outcome,
personal pin or travel record entered either study. These are
exploratory comparisons on previously examined data.

## Reading and reproducing the results

Each row is one experiment. Rows share decisions, so avoid adding
counts across examples or delays.

- `starts` counts all pre-setup atlas moves or all 40 station starts.
  `proposed` counts the subset passing at the earlier hour.
  `base_timed` counts original deadlines before 5 PM across starts.
  `never` and `timed` describe the wind example across those same starts.
- `wind`, `delay`, `either`, `combined` and `retained` partition
  proposals. `routes` and `issues` count distinct ordered pairs and
  forecast issues among combined failures only.
- For those failures the station file counts a definite loss from
  moving, a gain of at least five hours, a smaller nonnegative gain
  or unresolved classification. `stay_low` and `stay_high` give the
  change from skipping these drives in hours per start.

Run `python -S -m unittest discover -s research -p test_setup_wind.py`
and `python -S research/setup_wind_chart.py --verify` from the public
checkout. The full private replay needs the original archives, NumPy,
Node and the frozen drive and campsite records. Run
`python research/setup_wind.py --verify` and add `--save` to preserve
a local record. The replay compares all 1,629 setup trials with the
original choices. Python checks the displayed deadlines independently
from the km/h arrays. A separate calculation rechecked the two tables
and station bounds directly from individual reports.

Modified ECMWF IFS via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Wind and
gust values were converted to mph, adjusted in examples and summarized.
Station reports from SMN via CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php).
