# When should I read a portable wind meter?

**Stage 124 · 31 December 2026 · Retrospective timing study**

If you already plan to take a reading, **45 minutes past the hour** is a
useful starting point for a possible daytime comparison with an airport
report. Tap at the actual time you see the reading. Keep early and late
measurements too. [Plan a reading in the atlas](operations.md#plan-a-meter-reading)
or [try the Python exercise](learning.md#124-what-does-one-minute-cost).

![At 45 past the hour, 655 of 720 station hours had a report within five minutes. Only 347 kept the same report with all four nearby shifts. A minute later the count fell to 429.](summary/meter_clock.svg)

**No meter data were collected in this study.** The guide works offline
and never looks up airport wind. The research uses the printed minute of
a routine report. An airport's averaging period, sensor exposure, altitude
and location may differ substantially from conditions at a van. Even an
exact minute match cannot establish comparable wind.

## Choosing a time

For each airport, we took eight local hours each day from 9 AM through
the hour starting at 4 PM. The sample covers Tuesday through Saturday
after four October Mondays and three November Mondays in 2026. We used
six airports including Loreto, which had no nearby partner in the
[earlier comparison](airport_turns.md). The pilot used two local clocks.
For example, a northern 4 PM hour in November starts at midnight UTC
the next day.

We tried every five-minute mark. The nearest printed report had to be
inside **the same hour** and no more than five printed minutes away.
Identical reports count once. We rejected conflicting or tied nearest
records and a missing nearest speed. We used the report's availability
without assessing its wind value. Each hour of each airport has the same
weight. The different marks are alternatives for one reading.

We chose one time based on October counts. We allowed marks from 10 to
50 past to leave room for a ten-minute average and time to save it.
The largest count was **874 of 960 at :45**. Omitting any one airport
gave the same choice. The broader design and earlier November reporting
patterns were already known. This exercise is exploratory.

| Minute | October within five / 960 | November within five / 720 | November exact | Same report at all five nearby tap minutes |
|---|---:|---:|---:|---:|
| :35 | 262 | 237 | 0 | 0 |
| :40 | 670 | 519 | 237 | 400 |
| **:45** | **874** | **655** | **63** | **347** |
| :50 | 384 | 244 | 11 | 112 |
| :55 | 98 | 58 | 15 | 36 |

The last column tests shifts up to two whole minutes either way. It
uses all 720 November opportunities. If the priority were exact
minute matches or tolerance to mistiming, :40 would be worth testing on
a fresh period. The choice depends on the question. [All marks by airport and week](summary/meter_minutes.csv)

## Why a late tap matters

At :45, November coverage was 219, 217 and 219 out of 240 across the
three weeks. It ranged from 84 of 120 at San José del Cabo to 119 at
Tijuana. The seemingly consistent week totals hide a sharp cutoff.

| Tap | Same report as :45 | Lost matches | New matches | Total / 720 |
|---|---:|---:|---:|---:|
| :43 | 627 | 28 | 0 | 627 |
| :44 | 644 | 11 | 0 | 644 |
| :45 | 655 | 0 | 0 | 655 |
| :46 | 418 | 237 | 11 | 429 |
| :47 | 375 | 280 | 17 | 392 |

A report stamped :40 can match :45 but falls outside the window at
:46. This accounts for the 237 losses at :46. Eleven new matches
partly offset them. These are **minute labels**. We cannot infer
that the physical measurements were within 300 seconds. The app keeps
the full UTC tap timestamp and never rounds it to the suggested time.
[Shift counts](summary/meter_taps.csv)

Two matches to a clock do not guarantee a match to each other. A
:40 and a :50 report can both match :45. Across 480 November
opportunities for the four original pairs, both endpoints matched :45
in 385. In **97 of those 385** the reports were more than five minutes
apart. Only 288 met both requirements. Preserve the direct separation
test in future field comparisons. [Pair counts](summary/meter_pairs.csv)

## What happened to the missing comparisons?

The original airport study used a different clock. For each forecast
hour start, it selected the closest report within 20 minutes on either
side. That often gave a report **in the preceding hour**. We kept those
targets, home choices, predictions and outcomes fixed for this audit.

| November disposition | Pair hours |
|---|---:|
| Two selected reports at most five minutes apart | 299 |
| Two selected reports more than five minutes apart | 169 |
| A only | 5 |
| B only | 7 |
| Neither | 0 |

Checking every usable combination within the original windows recovered
**zero** of the 181 missing comparisons. Fetching the same reports again
cannot fix this. Nor can the same-hour planning exercise fill the gaps.

**One-sided sensitivity.** Each missing comparison originally allowed
a loss or gain of one qualifying hour. When only one end reported, we
fixed its contribution at the reported indicator for wind at or below
9 mph. If both reported at incompatible times we retained the full
−1 to +1 range. This only narrows the possible total under the additional
assumption that an isolated reading counts for that side.

One conclusion changed. For Mexicali to Tijuana on the November 23 issue,
the original bound was −15 to +5 hours. It narrowed to −14 to +4, ruling
out the five-hour target in this sensitivity. The other eight unresolved
cases stayed unresolved. No move was confirmed. These results leave the
original study's nine unresolved outcomes intact.

For La Paz to Cabo San Lucas in that same week, the original lower
bound was −1. Replacing a missing comparison with a known +1 raises
that bound by two. At least three such favorable comparisons would
be needed to reach +5. From the upper bound of +21 it would take at
least nine known losses to fall below +5. These are best-case counts
for resolving the question in each direction. They say nothing about
the unseen wind. [Bounds and counts by pair and week](summary/meter_gaps.csv)
include a blank minimum when that conclusion is impossible. October rows
are diagnostic only because the same weeks selected home.

## Reproduce and interpret

[Design](meter_clock_design.md) · [Driver](meter_clock.py) ·
[Chart source](meter_clock_chart.py) · [Tests](test_meter_clock.py)

The figure and exercise use only public aggregates. At the repository root run

```powershell
python -S -m unittest discover -s research -p test_meter_clock.py
python -S research/meter_clock_chart.py --verify
```

The full offline replay requires Node, the frozen airport screen, the
[original airport replay](airport_turns.md#reproduce-the-comparison) and
the original private observation archive. Run
`python -S research/meter_clock.py --verify`. Add `--save` to retain a
private report with receipt references, design and code digests, station
minute selections and software versions. A separate search using the
original UTC timestamps reproduced the 20,160 possible tap comparisons,
1,120 original pair hours, 1,120 same-hour pair opportunities and
210 grouped shift counts.

Routine airport reports came from the
[Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/request/download.phtml?network=MX__ASOS).
The reused pilot calendar and decisions use ECMWF IFS through
[Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
This audit groups historical report times and recalculates bounds.
It does not establish live publication delay or forecast skill. No
winter outcomes, personal check-ins or campsite coordinates entered it.
