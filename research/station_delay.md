# Did the missing wind reports arrive later?

**Stage 134 · 31 December 2026 UTC · Exploratory availability check**

No. The [earlier comparison](drive_stations.md#where-one-meter-could-help)
found three routes that depend on one destination station. It matched
96 of 120 scheduled daytime hours. The other 24 hours covered three
daytime periods, December 17–19. **None of the affected station’s 15 files included
a report for any of those hours.** Both feeds had a successful download on each day
from December 17 through 21.

| Destination reference | Daytime hours matched by Dec 21 | By Dec 31 at 21 UTC | Days with at least six | Complete five-day blocks |
| --- | ---: | ---: | ---: | ---: |
| Same forecast point as the camp, three routes | 96 / 120 | 96 / 120 | 12 / 15 | 2 / 3 |
| Different forecast point, four routes | 120 / 120 | 120 / 120 | 15 / 15 | 3 / 3 |

The first cutoff is 00 UTC. Each cutoff excludes files received at
or after that instant. The two rows describe different instruments
in different places. This comparison cannot tell us whether sharing
a forecast point improves a wind prediction.

[Design](station_delay_design.md) · [Availability at six cutoffs](summary/station_delay_availability.csv)
· [Download checks](summary/station_delay_downloads.csv) · [Python lesson](learning.md#134-did-the-missing-hours-come-back)

## What the receipts establish

The affected station's file received on December 20 contained
reports from 16 of the earlier study hours and zero from the missing
period. The comparison station's file that day included all 24 target
hours as well as 16 earlier hours. Repeated files may cover the same
hours. Summing them would overstate coverage.

A missing hour could arise if a report were outside the planned
minute, had a blank speed, or conflicted with another copy. We looked
at every reported minute in each target hour. **There were no
timestamps in the gap.** The later files didn't change any selected
minute, add a match or remove one in either calendar. No additional
data request or repair was needed to reproduce the result.

We cannot tell whether the missing reports were never measured,
were delayed or were omitted from the available exports. A successful
download can repeat old data. The useful check for future fieldwork
is whether report times keep advancing and whether the important
hours have coverage. Any future recovery belongs in a new audit with
its own cutoff.

## How this affects a camping decision

Open [What if the wind forecast is off?](operations.md#what-if-the-wind-is-off-by-2-mph)
for a proposed move. The atlas now distinguishes the distance to
the forecast point from the distance to the nearest station in its
saved station layer. One station serving both ends cannot measure
a difference between camps. Two stations may still share one forecast
point. Even two well-separated stations can differ from the camps
in exposure or reporting coverage.

The display uses the dated atlas snapshot. These two historical
references do not receive special labels in the app. Scores, alerts,
saved choices and forecast requests are unchanged.

## Reproduce the checks

The [driver](station_delay.py) takes the two fixed identities and
daily counts from the original private replay. It checks the roster,
holds, station headers, download hashes and request records. It
filters by timestamp before parsing weather fields. Only the original
daytime starts on December 1–5, 8–12 and 15–19 enter, with the original
[station and minute rules](meter_networks_design.md). It checks all
copies of a timestamp at each cutoff. Revisions received later cannot
change the earlier result. A day needs six matched hours. A block
requires five qualifying days. The gap and other days partition the
first station. They are already included in its total.

In the public checkout, run the [exercise](learning.md#134-did-the-missing-hours-come-back)
and the tests below. No camp coordinates or raw inputs are required.

```sh
python -S -m unittest discover -s research -p test_station_delay.py
node --test research/test_planner.js
```

With authorized local inputs, run `python -S research/station_delay.py --verify`
and `node research/check_station_pair.js`. The browser check uses
an archived forecast, controlled station changes and isolated storage.
The study compares availability only. No winter evaluation hours,
personal decisions or reserved observations enter. It leaves prior
results unchanged.

Station observations via [SMN and CONAGUA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php).
Route grouping uses the [previous study and credits](drive_stations.md#reproduction),
including modified ECMWF IFS forecasts via
[Open-Meteo](https://open-meteo.com/en/docs/single-runs-api)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Fuente: INEGI, Red Nacional de Caminos 2026.
