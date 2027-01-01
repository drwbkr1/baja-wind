# When would moving put you ahead?

**Stage 163 · January 1, 2027 UTC · Forecast replay**

An alternative can offer more comfortable hours over a stay even if you lose time getting there. In 33 five-day forecasts that favored moving, a noon arrival put **12 behind, 16 level and five ahead** by the first evening. All 33 still had at least five extra comfortable hours over the full stay.

These are forecast comparisons. We have no measurements of how those moves would have felt at camp.

## In the atlas

- **Why stay?** shows the first day and the full stay under each of four setup times. Read down one column. A negative number means less comfortable time than staying. Green on the bottom row means the hours test passes. The Daytime, General, distance and consistency checks can still favor staying.
- When a column starts behind and ends ahead, the example explains when moving pulls ahead and stays there. It uses noon when possible, otherwise the earliest displayed time with that pattern. A tie or later deficit resets the lead. No setup time is selected for you.
- In a **trip preview** the travel-day line uses the same setup range as the total. A 2 PM cutoff includes arrivals through 2 PM. Specifying one time gives one answer, even if the planner then favors staying.
- **Check before leaving** shows the travel-day difference for the saved plan and trial or newer run when a full comparison is available. As in the totals above it, an unknown setup covers the entire 9 AM to 5 PM range in this check. Keep the original forecast separate from the trial. If travel has begun, use the existing remaining-hours check.

## Why the full stay matters

Imagine five days with a noon setup. Subtract comfortable time at home from comfortable time you could use after moving. Suppose the daily differences are −4, +5, −1, +1 and +1. You finish the first day four hours behind and the next day one ahead. A tie on day three breaks that lead. You stay ahead from day four and finish with two extra hours. The five-hour minimum would still favor staying.

A comfortable hour starts between 9 AM and 4 PM local time and scores at least 80 before rounding, with wind and gusts included. The setup hour itself counts. Staying keeps the entire day at home. A delay before departure changes neither option on the waiting dates, so the comparison starts on the actual travel date. Daytime and General remain full-day scores.

## How often did a trip start behind?

The [design](travel_day_design.md) uses the [same December searches](stay_time.md) and the same leading alternative. The two groups below are the original decisions before specifying setup. Positive totals in the stay group refer to the leading alternative if the traveler had moved.

| Initial decision | Setup | Comparisons | Ahead overall | Of those, behind on day one | Tied on day one | Ahead on day one |
|---|---|---:|---:|---:|---:|---:|
| Move | 9 AM | 33 | 33 | 3 | 13 | 17 |
| Move | Noon | 33 | 33 | 12 | 16 | 5 |
| Move | 3 PM | 33 | 33 | 17 | 15 | 1 |
| Move | 5 PM | 33 | 33 | 21 | 12 | 0 |
| Stay | 9 AM | 447 | 225 | 32 | 77 | 116 |
| Stay | Noon | 447 | 167 | 77 | 52 | 38 |
| Stay | 3 PM | 447 | 135 | 85 | 35 | 15 |
| Stay | 5 PM | 447 | 122 | 77 | 45 | 0 |

The 12 noon moves starting behind came from five directed camp pairs on four local start dates. Four held a lead from the second evening. The other eight did so on day three or four. Keeping only the first forecast for each origin and local start date leaves five of 21 moves starting behind. Results across the same places, weather and overlapping dates are dependent.

Of 167 leading alternatives with a positive five-day gain at noon despite a stay recommendation, 77 started behind. Of the 93 with at least five extra hours, 35 started behind. All these alternatives failed at least one other test. Another 160 of the 640 five-day searches had no comparable destination.

## Reproduce the comparison

The [216 public rows](summary/travel_day.csv) separate the original decision, stay length, first-issue restriction and setup time. `behind` and `tied` refer only to the `positive` group. `behind_enough` is the subset of `enough` with a first-day loss. Among the positive trips starting behind, `lead_day_two` and `lead_last` count when the lasting lead began. These two columns overlap for a two-day stay. Dates, directed routes and forecast cell pairs also refer to trips that started behind and finished ahead.

We replayed all 20 available issues from 29 scheduled slots, 32 eligible starting camps and six stay lengths. Default settings searched for free alternatives within 100 km direct on distinct forecast points. Python checked the original ranking, independently counted the slots at all nine setup hours for each comparable search and compared the first day, net gain and lasting lead with JavaScript. The browser checks also cover separate local clocks, saved decisions and late arrivals. There are no private destinations, travel histories or winter outcomes in these tables.

[Try the Python exercise](learning.md#163-when-does-a-move-stay-ahead). With only public files run the following.

```sh
python -S -m unittest discover -s research -p test_travel_day.py
node --test research/test_setup_range.js
```

Use `python -S research/travel_day.py --verify` with Node and the original [private inputs](gain_hours_design.md) and road layers. Run `node research/check_travel_day.js` with Playwright and the built atlas.

Modified ECMWF IFS via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The atlas scored wind and gusts and compared setup times. [Road data and assumptions](rnc.md#sources-and-checks) from INEGI, Red Nacional de Caminos 2026.
