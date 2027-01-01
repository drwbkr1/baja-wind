# Baja Wind learning companion

## 1. Which forecasts can we actually check?

Spend five minutes on one distinction. The time a weather model starts its calculation can be hours earlier than the time we receive its output. If a run started at 12 UTC, arrived at 19 UTC and predicted 18 UTC, we acquired that estimate too late to use it for an 18 UTC decision. Its 20 UTC target was still in the future.

Run the read-only [archive inspector](inspect_archive.py) from the project root. It needs an existing local station archive. It never contacts the provider.

```sh
python research/inspect_archive.py
```

### Read one row

- **Initialization** identifies a model run. **Retrieved** gives the receipt time for the raw file. The short digest lets you identify the file within the report. Use the full SHA-256 digest from the database to verify it.
- **Slots** counts expected station and lead-hour rows, including null values. **Speeds** counts numeric values, including zero. The source uses km/h, while the atlas displays mph.
- **Future** counts numeric speed forecasts with a target strictly later than retrieval. Some of these hours have yet to happen. An observation must arrive separately. A prediction used to make a real plan must also have been available when that plan was issued.

### Why do the totals differ?

Suppose four model runs predict the same station at 14 UTC. The station reports at 14:00:05. Four forecasts can be scored against one reading. There is one distinct station-hour of evidence. Reusing that reading does not give four independent tests of a weather event.

The inspector looks for a single timestamp during the first minute of each UTC hour. A measurement a few seconds after the hour qualifies. Two distinct timestamps in that minute make it ambiguous. A later revision at the same timestamp replaces the earlier value for this coverage check. Off-hour airport reports need a different alignment rule.

### Follow a value in Python

Run this example from the root in an interactive Python session. It reads a single station forecast and its source receipt without changing the archive.

```python
from pathlib import Path
import sqlite3

path = Path("data/archive/wind.sqlite3").resolve()
db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
row = db.execute("""
    SELECT f.station, f.init_utc, r.fetched_utc, f.lead_h, f.valid_utc, f.speed_kmh
    FROM forecast f JOIN raw r ON r.key = f.source_key
    WHERE f.speed_kmh IS NOT NULL AND f.valid_utc > r.fetched_utc
    ORDER BY f.init_utc DESC, f.station, f.lead_h LIMIT 1
""").fetchone()
db.close()
if row:
    station, init, receipt, lead, target, speed = row
    print(station, init, receipt, lead, target, round(speed / 1.609344, 1), "mph")
```

Check whether the target equals initialization plus the lead in hours. Compare the target with receipt, then ask whether a camper had actually seen it. An archive can establish availability to the system. Only the decision history can establish what the planner displayed at issue.

### Where to look next

Open the private station explorer at `data/pilot/explore.html` after running the pilot. Compare two weeks at the same station. Watch how the timing of errors changes. The source for each point is the private `matched.csv`. In [evaluate.py](evaluate.py), follow `station`, `forecasts` and `ranking` to see the cleaning rules, eastward and northward components, and three-day comparisons.

The inspector's current station screen describes this snapshot only. Historical training requires a separate check of revisions and flags available at each decision. Neither a successful match nor a nearby station establishes what the wind felt like at a beach.

## 2. Does a better wind estimate change the choice?

Run `python research/prospective.py --pilot` against the original local autumn snapshot. This command uses already inspected data, with four weeks of fitting followed immediately by four weeks for comparison. It leaves the winter study untouched.

| Method | Mean absolute error over 1,329 hours | Calmer station within 200 km | Within 100 km |
|---|---:|---:|---:|
| Raw IFS | 2.826 mph | 15/30 | 7/15 |
| Station offset | 2.498 mph | 24/30 | 13/15 |
| Station average by hour | 2.366 mph | 27/30 | 12/15 |
| Hourly average from the opposite sector | 2.633 mph | 14/30 | 7/15 |

Look at the last row. This method estimates wind speed more accurately on average than raw IFS here. It still picked the calmer station one fewer time at 200 km. Small improvements in average error need not change the order of two locations correctly.

The station average uses the same hourly pattern every day. If the window always includes the same hours, it will always prefer the same member of a given pair. In this replay the usual order changed only three times. Raw IFS identified one of those changes and predicted 13 reversals when the usual order held. Four recurring pairs contributed to the 200 km count. Three pairs share southern stations. These are exploratory diagnostics with limited independent evidence.

### Trace one comparison

In [benchmark.py](benchmark.py) follow `_fit` and `_decision`. The offset adds the station's average past error correction to each forecast. The regional method uses the opposite sector's hourly means and weights nearer donors more heavily. It needs no earlier wind observations at the target. In the paired evaluation, a predicted A-minus-B gap below zero favors A. Observations determine the outcome only after the forecast gap is fixed.

Use `python research/prospective.py` to see when the [winter study](protocol.md) can be evaluated. Compare the eligible issues and late arrivals. A missing model run stays in the denominator. In [asof.py](asof.py), notice how the receipt cutoff is applied **before** selecting the latest revision. Reversing that order would let a later correction erase information available when the method was fitted.

## 3. How much of the gain survives the drive?

Try this small Python example. A three-day forecast offers six extra comfortable hours. Four fall on the first morning. Each number in the list is the start of an hour at the destination with a score of at least 80.

```python
first_day = [9, 10, 11, 12]
extra_hours = 6
days = 3
for ready in [9, 12, 13, 17]:
    missed = sum(hour < ready for hour in first_day)
    remaining = extra_hours - missed
    print(ready, remaining, "consider moving" if remaining >= days else "stay")
```

Noon leaves three extra hours. By 1 PM only two remain. The wind forecast is identical in both cases. Try replacing 12 with 15 and see when the advice changes. A windy hour spent driving costs no comfortable time in this calculation.

In [planner.js](planner.js), `summarize` creates `firstComfort`, `travel` calculates the remaining gain and `evaluate` tests the leading wind choice. A private decision export retains `hoursGained` before travel and the assumed setup hour in `options.arrival` if supplied. Those values are forecasts and assumptions. They provide no evidence that the trip happened.

## 4. Are nearby roads actually connected?

Read the [offline road experiment](roads.md). With the private report present, run this example from the project root. Replace the folder name if you used a different snapshot.

```python
from pathlib import Path
from collections import Counter
import json

report = json.loads(Path("data/roads/dec15/road-study-v1.json").read_bytes())
for profile in ["roads", "include_tracks"]:
    checks = [pair[profile] for pair in report["pairs"]]
    print(profile, Counter(check["status"] for check in checks))
    print("Sensitive to fords", sum(check.get("ford_sensitive", False) for check in checks))
```

Each pair appears in both directions because a one-way road can change the return trip. Follow `nearest` and `paths` in [road_study.py](road_study.py). One finds a node close to a camp. The other asks whether the graph connects two such nodes. Neither establishes that a van can reach the selected spot.

## 5. When does one more day here help?

Try this example from a simulated three-day trip. Your current camp has a calm first day. The other camp has a windy first day and two calm days after that. Each list holds the starts of comfortable hours in local time.

```python
calm = list(range(9, 17))
here = [calm, [], []]
away = [[], calm, calm]
ready = 12

def outdoor_hours(depart):
    before = sum(len(day) for day in here[:depart])
    arrival = sum(hour >= ready for hour in away[depart])
    after = sum(len(day) for day in away[depart + 1:])
    return before + arrival + after

print("Stay", sum(len(day) for day in here))
print("Leave tomorrow", outdoor_hours(0))
print("Wait one day", outdoor_hours(1))
```

The totals are 8, 16 and 21. Waiting preserves eight hours at home and costs three hours on the second morning. Both trips end on the same date. Try changing the setup time. The [planner](planner.js) also checks wind scores, losses on individual days and travel effort. The largest total alone cannot decide whether to pack up.


## 6. How often does a new forecast change the choice?

In one simulated trip, the forecast for the starting camp improved from 10 to 21 comfortable hours over three days. The destination slipped from 24 to 23. The fresh planner would stay. The saved plan saw only a slight decline where the camper intended to go. Both answers follow their rules. Which comparison would you want to see before packing up?

Try this exercise from the project root. It uses only the [weekly totals](summary/stability.csv) and the Python standard library.

```python
import csv
from pathlib import Path

with Path("research/summary/stability.csv").open(encoding="utf-8") as data:
    weeks = list(csv.DictReader(data))

def total(column):
    return sum(int(week[column]) for week in weeks)

print("With alternatives", total("compared"))
print("Highest Daytime changed", total("daytime_changes"))
print("Fresh planner changed", total("fresh_changes"))
print("Changed while the saved plan held", total("changed_without_review"))
print("All plans monitored", total("plans"))
print("Early reviews", total("reviews"))
print("Reviews on morning checks", total("morning_reviews"))
print("Reviews on both schedules", total("both_schedules"))
```

A watch means the starting camp had no qualifying alternative. That camp can still get windier. Verify that `total("compared") + total("watch") == total("plans")`. Compare `reviews` with `reviewed_cell_weeks` to see how often plans shared the same weather signal. Inspect one week at a time before drawing conclusions from the total.

For the next step, follow [the replay](stability.md) from `prepare` in [Python](stability.py) to `episode` and `follow` in [JavaScript](stability.js). The former assembles validated forecast issues. The latter use the atlas's own decision rules. Can you explain why a different morning routine changes the review count even though the underlying forecasts are identical?


## 7. Is the saved trip still worth it?

Suppose the destination promises three calm days and you can arrive by noon tomorrow. Then a new forecast says your current camp will also be calm. Try this synthetic version of [Check before leaving](operations.md#check-before-leaving). Each number is a comfortable hour's start in the local clock of the site.

```python
calm = list(range(9, 17))
destination = [calm, calm, calm]
saved_home = [[], [], []]
latest_home = [calm, calm, calm]

def usable(days, first_hour):
    return sum(h >= first_hour for h in days[0]) + sum(map(len, days[1:]))

def compare(home, ready=12, here_from=9, there_from=9):
    stay = usable(home, here_from)
    move = usable(destination, max(ready, there_from))
    return stay, move, move - stay

print("Saved", compare(saved_home))
print("Latest", compare(latest_home))
print("Saved after 10:30", compare(saved_home, here_from=11, there_from=11))
print("Latest after 10:30", compare(latest_home, here_from=11, there_from=11))
```

Before departure, the forecast gain changes from +21 to −3 hours. If you check again at 10:30 AM with both clocks aligned, only six whole daytime hours remain at home today. Moving would still give you five today. The latest difference is now −1 hour.

Try changing `ready` or using different clock times for the two sites. In [planner.js](planner.js), `checkMove` applies these limits to both forecasts and keeps the original dates. A changed advantage can be useful information even if the destination never receives a wind warning.

## 8. Do hills change the choice?

A 10 mph wind from the west blows eastward. To estimate shelter, look **west** toward the incoming air. Suppose the highest obstruction on that ray rises 100 m above the station at a distance of 2 km. How much of the horizon does it block?

```python
from math import atan2, degrees

angle = degrees(atan2(100, 2000))
print(round(angle, 2))
```

That gives 2.86°. Try doubling the distance. In [exposure.py](exposure.py), `profile` finds the largest uphill angle on each of three nearby rays and averages them. `anomalies` subtracts the station's average across the compass. A positive value means this direction faces more obstruction than usual for that site. [The model](exposure_study.py) multiplies that difference by the forecast wind speed. It learns whether this term helps correct errors from measurements in the other region.

### Check the result in five minutes

This example runs from the public checkout with standard Python. The [scores](summary/exposure.csv) summarize the same three weeks in several ways. Pick one panel, group and comparison at a time to avoid double counting.

```python
from pathlib import Path
import csv

with Path("research/summary/exposure.csv").open(encoding="utf-8") as stream:
    scores = list(csv.DictReader(stream))

def compare(panel, group):
    rows = {r["method"]: r for r in scores if r["panel"] == panel
            and r["group"] == group and r["scope"] == "transfer"}
    for name in ["raw", "weather", "direction", "both", "opposite"]:
        r = rows[name]
        print(group, name, r["mae_mph"], "mph",
              r["correct_200km"], "of", r["pairs_200km"], "correct",
              r["detected"], "of", r["observed_reversals"], "reversals detected",
              r["false_reversals"], "false reversals")

compare("six", "all")
compare("six", "north")
compare("omit_cabo_pulmo", "north")
```

Read `direction` and `both` first. Adding geographic information reduces average speed error in the north but leaves three of six comparisons correct. Remove just one **southern training station** and the number correct drops to zero for `both`. The same six northern windows are being tested. Now try `compare("six", "south")`. Does the model with the lower speed error make the better choice?

The [study](exposure.md) explains who supplied the measurements. In the code, `ridge` fits the error in the original forecast. A penalty discourages very large slopes, and `predict` adds the estimated error back to that forecast. The `opposite` check looks downwind while keeping the true forecast vector. If the direction of the hills really matters, where should the upwind version have an advantage?

## 9. How many new places do 48 comparisons represent?

Suppose a station's readings are affected by a nearby wall. How many comparisons could that change? The [coastal screen](station_screen.md) counts each station once, then finds pairs whose instruments reported at the same hours. Use these two public tables from the project root.

```python
import csv
from collections import Counter
from pathlib import Path

def read_table(name):
    path = Path("research/summary") / name
    with path.open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream))

sites = read_table("station_screen.csv")
pairs = read_table("station_pairs.csv")
new = {row["station"] for row in sites if row["first_reason_or_role"] == "candidate"}
print("Candidates", sorted(new))

uses = Counter()
for row in pairs:
    ends = {row["station_a"], row["station_b"]}
    for station in ends & new:
        uses[station] += int(row["usable_windows"])

for station in sorted(new):
    print(station, uses[station])
```

The two candidates have 48 and zero usable comparisons. All 48 involve the same Ensenada instrument, so an error there could affect the entire group. Santa Rosalía has hourly readings but lacks a qualifying partner within 200 km. It could still help test individual wind speeds.

Try adding `if row["within_100km"] != "1": continue` inside the loop before counting. Ensenada now contributes 16. In the [distance table](summary/station_counts.csv), look at the `mixed` rows for a 10 km coastline limit. Why does the number of pairs change with search radius while `disjoint` stays at one? If two candidates ever appear together, summing the counter would credit their pair twice. Count rows separately when you need the number of comparisons.

## 10. Would a small wind change undo the move?

At the default settings an hour with 7 mph wind and a 15 mph gust scores 90. Increase the wind alone to 9 mph and it still scores 80, just enough to count as comfortable. Increase the gust to 17 mph too and the score drops to 78. You lose a whole comfortable hour in the table even though the score changed only two more points.

How often did changing one camp by 2 mph make a proposed move fall short? Use the [weekly counts](summary/wind_test.csv) from the [autumn replay](stability.md#how-much-would-2-mph-matter). Run this from the project root.

```python
import csv
from pathlib import Path

with Path("research/summary/wind_test.csv").open(encoding="utf-8") as stream:
    weeks = list(csv.DictReader(stream))

def total(column):
    return sum(int(row[column]) for row in weeks)

# A move can fall short in both examples. Count that move only once.
either = total("calmer_short") + total("windier_short") - total("both_short")
assert either == total("either_short")
print("Moves", total("moves"))
print("Fell short in an example", either)
print("Fell short in the next forecast", total("next_short"))
print("Fell short in an example but passed next time",
      either - total("either_and_next_short"))
```

The four answers are 20, 19, 6 and 13. Find the week starting October 12. All four moves fell short in an example, yet all four still qualified in the next forecast. What would an automatic veto have done that week?

The next forecast is another prediction. To find out whether you would actually have gained comfortable hours, you would need measurements at both camps over the same dates. Several simulated moves share forecast points, so counting more moves need not give you more independent evidence.

## 11. When do two forecast errors cancel?

Imagine choosing between two beaches. The forecast says A will have 8 mph wind and B will have 9 mph. A three-day difference of −1 mph favors A. What happens if the forecast is 3 mph too low at both sites? Try this with invented readings.

```python
from statistics import mean

forecast_gap = 8 - 9
# Each tuple holds actual minus predicted mph at A and B in the same week.
errors = [(3, 3), (-3, -3)]
paired = [forecast_gap + a - b for a, b in errors]
crossed = [forecast_gap + a - b for a, _ in errors for _, b in errors]
for gaps in (paired, crossed):
    print(gaps, "mean", mean(gaps), "fraction favoring A", sum(g < 0 for g in gaps) / len(gaps))
```

When both places change together, the gap stays at −1. Mixing weeks gives four possibilities, including +5, which favors B. The average remains −1. Try replacing the pairs with `[(3, -3), (-3, 3)]`. Which list now has a wider spread?

Now suppose the observed difference is −1 mph. A forecast of +0.1 misses by only 1.1 mph and chooses B. A forecast of −3 misses by 2 mph and chooses A, correctly. Look for this tradeoff in the [public November results](summary/paired_scores.csv) from the project root.

```python
import csv
from pathlib import Path

with Path("research/summary/paired_scores.csv").open(encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

for row in rows:
    if row["support"] == "complete" and row["group"] == "all":
        print(row["method"], round(float(row["gap_mae_mph"]), 2), "mph error",
              row["correct"], "correct out of", row["n"])
```

The station offset has the smallest average error, 2.24 mph, with 11 correct choices. Using the usual speed by hour gives 2.55 mph error with 15 correct choices. All of these observations come from stations we have seen before. The [study and figure](paired_errors.md) show how the picture changes between station pairs.

Try changing `complete` to `six_per_day`. Six more comparisons enter, all involving La Paz. Then change `all` to `north`. Why does the northern count stay at six under either rule?

## 12. Is a detour worth the drive?

A move can be attractive across a bay and much less appealing once you drive around it. How often could distance alone change the decision? Start with the [weekly counts](summary/detours.csv) from the autumn replay. Run this from the project root.

```python
import csv

with open("research/summary/detours.csv", newline="", encoding="utf-8") as source:
    weeks = list(csv.DictReader(source))

moves = sum(int(row["moves"]) for row in weeks)
print("Original moves", moves)
for km in (50, 100):
    short = sum(int(row[f"extra_{km}_km_short"]) for row in weeks)
    print("Extra km", km, "Still worth moving", moves - short)
```

You should see 20 original moves, then 16 and 8 that still meet the rule. We rounded each original straight-line distance up to the next whole km before adding the extra distance. All other inputs stayed the same. The trips that fall short at 50 extra km also fall short at 100. Subtract 8 from 16 to find how many more trips changed when the detour doubled.

Try a 20-point Daytime gain. Subtract the minimum 15 points and divide the remaining 5 by the cost of 0.05 points per km. How far could you go? What happens if backtracking costs another 5 points? These are [preferences to test](operations.md#check-the-road-distance). We still need actual travel and comfort observations to evaluate them.

## 13. Which trips can we still compare?

Suppose a new access report puts one beach on hold. If that beach was your destination, you can compare the revised recommendation with your original one. If it was the starting point, the planner can no longer run the comparison. Counting those cases as stays would make staying look more common.

Run this from the project root with the [public weekly counts](summary/catalog.csv).

```python
import csv

with open("research/summary/catalog.csv", newline="", encoding="utf-8") as source:
    weeks = list(csv.DictReader(source))

def total(column):
    return sum(int(week[column]) for week in weeks)

paired = total("moves") - total("excluded_moves")
changed = total("different_move") + total("move_to_stay") + total("move_to_watch")
assert paired == total("same_move") + changed
print("Different fresh decisions", changed, "of", paired, "comparable moves")
print("Wind warnings alongside access reviews", total("both_reviews"), "of", total("wind_reviews"))
```

You should get 3 of 18 and 4 of 9. The first answer compares two fresh decisions with the same weather. The second counts saved plans that needed both kinds of review. Those plans kept their original decisions.

Try subtracting `excluded_origins` from `origins`. Why are eight cases missing from the full comparison, yet only two are missing from the moves? The same starting camp appears every week. The planner only favored moving from it twice.

## 14. Did the new camps fill a gap?

The beach search returned seven watches before the expansion and seven afterward. Did it help? Start with the [coverage table](summary/camp_coverage.csv). Each row summarizes one catalog, a set of starting camps and a filter. A watch means no comparable destination. Stay and move both mean the planner could compare.

```python
import csv

with open("research/summary/camp_coverage.csv", encoding="utf-8", newline="") as source:
    rows = list(csv.DictReader(source))

for row in rows:
    total = int(row["origins"])
    compared = int(row["stay"]) + int(row["move"])
    assert compared + int(row["watch"]) == total
    if row["scope"] == "beach":
        print(row["catalog"], row["starting_set"], compared, "of", total)
```

Read the first two lines together. The same 23 starting camps now have 18 comparisons, up from 16, with four potential moves each time. The third line includes four new starting points. Two of those also lack a free beach comparison, which brings the watch count back to seven.

Try changing `beach` to `free`, then to `all`. Which comparison isolates the effect of including paid and uncertain fees? All rows use the same forecast. They describe coverage for one set of dates. The [journal](journal.md) explains how we held the weather fixed and why the results cannot measure forecast accuracy.

## 15. When do two forecasts agree on a move?

A second way to choose the grid point changes the number of move suggestions. Does it simply remove a few marginal moves? Open the [chart](summary/grid_choice.svg), then use the [camping table](summary/grid_camps.csv) to reconstruct the four outcomes.

```python
import csv

with open("research/summary/grid_camps.csv", encoding="utf-8", newline="") as source:
    weeks = [r for r in csv.DictReader(source)
             if r["scope"] == "common" and r["issue_utc"][:7] in ("2026-10", "2026-11")]

def total(key):
    return sum(int(r[key]) for r in weeks)

land_only = total("lost_move")
nearest_only = total("new_move")
both = total("land_move") - land_only
neither = total("land_stay") - nearest_only
assert both == total("nearest_move") - nearest_only
compared = total("origins") - total("land_watch")
assert both + neither + land_only + nearest_only == compared

print("Both move", both, "Both stay", neither)
print("Land only", land_only, "Nearest only", nearest_only)
print("Changed", land_only + nearest_only, "of", compared)
```

You should get 4 joint moves, 139 joint stays and 18 disagreements. The totals of 16 moves for land and 10 for nearest differ by just six. Subtracting those totals hides six new moves in the opposite direction. We excluded 28 watches because there was no shared alternative to compare.

For a second question, use the [station table](summary/grid_stations.csv). Select `metric=decisions` and `level=pair`. Compare `correct` for `land` and `nearest` within each pair. Which station appears in both pairs with a net gain? The [study](grid_choice.md) explains why changing a grid point and making a better trip are separate questions.

## 16. Do two stations report at the same time?

Suppose we want 45 minutes of wind readings in an hour at two stations. One reports early and the other late. How many minutes can we compare?

```python
early = set(range(45))
late = set(range(15, 60))
print(len(early), len(late), len(early & late))
```

Both have 45 readings. The `&` keeps only the minute numbers in both sets. That leaves 30, so this hour fails the 45-minute rule.

Now check the [coastal study](coastal_minutes.md) using only the [public counts](summary/coastal_overlap.csv). Each three-day window needs at least six matching hours on **each** day.

```python
import csv

with open("research/summary/coastal_overlap.csv", encoding="utf-8", newline="") as source:
    rows = list(csv.DictReader(source))

for row in rows:
    if row["field"] == "speed":
        hours = int(row["simultaneous_hours"])
        possible = int(row["possible_hours"])
        print(row["rule"], f"{hours / possible:.1%} of hours",
              row["windows"], "of", row["possible"], "windows")
```

With 45 minutes required, 355 of 384 hours qualify. Requiring all 60 minutes costs 25 hours but only one three-day window. Why might losing one hour matter more than losing several? Think about a day with six qualifying hours compared with one that already has fewer than six.

Try changing `speed` to `both` to require direction too. Identical counts tell us that the direction field is present and within range at the matching minutes. We still need to learn what reference the instrument uses for direction.

## 17. Can you count on two hours outside together?

Two forecasts both give four comfortable hours. Which one leaves time for a two-hour breakfast outside after you finish setting up at 11 AM?

The numbers below are synthetic hourly comfort scores starting at 9 AM. A value of 80 qualifies. Use the original scores before rounding.

```python
from itertools import groupby

days = {
    "Scattered": [90, 70, 82, 79.8, 84, 68, 81, 65],
    "Together":  [90, 82, 84, 81, 72, 69, 66, 64],
}

def outside(scores, ready):
    hours = [(hour, score >= 80) for hour, score in enumerate(scores, 9)
             if hour >= ready]
    runs = [list(group) for ok, group in groupby(hours, key=lambda x: x[1]) if ok]
    longest = max(runs, key=len, default=[])
    window = (longest[0][0], longest[-1][0] + 1) if longest else None
    return sum(map(len, runs)), window

for name, scores in days.items():
    print(name, outside(scores, ready=9), outside(scores, ready=11))
```

At 11 AM the scattered forecast leaves three comfortable hours, each on its own. The other forecast leaves just two, together from 11 AM to 1 PM. The end of a window is when the last comfortable hour finishes. Python's `max` returns the first longest run when lengths tie.

Try `ready=17` and then replace 79.8 with 80. The planner [marks missed hours](operations.md#daytime-by-hour) with dashes and keeps the unrounded cutoff. The move test still uses the total gain in comfortable hours. Whether uninterrupted time matters enough to change that rule is a question for field use.

## 18. Is the same warning still in the next forecast?

A warning can cover hours that will have passed before you next open the atlas. Counting those as forecasts that improved would give the wrong answer. Start with the [warning timing table](summary/alerts.csv) and the main twice-daily schedule. The example assumes you open each run ten hours after initialization.

```python
import csv

with open("research/summary/alerts.csv", encoding="utf-8", newline="") as source:
    schedules = {row["schedule"]: row for row in csv.DictReader(source)}

row = schedules["10h"]
outcomes = ["repeated", "below_trigger", "partial", "elapsed", "last"]
counts = {k: int(row[k]) for k in outcomes}
assert sum(counts.values()) == int(row["alerts"])

comparable = counts["repeated"] + counts["below_trigger"]
print("Full windows", comparable, "of", row["alerts"])
print("Still meet the same test", counts["repeated"], "of", comparable)
print("Distinct forecast cells by week", row["comparable_cell_weeks"])
```

Five of nine warnings still had a full window to check. Only one of the five met the same test again. Those five represent four forecast cells counted separately by week, since two plans shared a cell. These counts describe changes between forecasts. They cannot establish that a warning was right or wrong.

Try `morning`. How many first warnings happened at the last scheduled check? The [replay notes](stability.md#did-the-next-check-show-the-same-decline) explain what happens to each warning.

## 19. When is a forecast complete?

Imagine two requests for the same forecast run. The first returns 40 weather points and the second times out. You still have 17 records from yesterday. Adding them gives the expected count, but each camp must be compared using the same forecast run.

This example uses invented point numbers and UTC times. Each tuple holds the model initialization, retrieval time and point numbers.

```python
from datetime import datetime

expected = set(range(57))
issue = "2027-01-02T00:00Z"
first = (issue, "2027-01-02T06:15Z", set(range(40)))
older = ("2027-01-01T12:00Z", "2027-01-01T19:10Z", set(range(40, 57)))
retry = (issue, "2027-01-02T06:30Z", set(range(40, 57)))

def ready_at(batches):
    seen = set()
    times = []
    for run, fetched, points in batches:
        if run != issue or seen.intersection(points):
            return None
        seen.update(points)
        times.append(datetime.fromisoformat(fetched))
    return max(times) if seen == expected else None

print(ready_at([first]))
print(ready_at([first, older]))
print(ready_at([first, retry]))
```

Only the last combination works. All the data were available by 06:30 UTC even though the model started at midnight. The first response keeps its own 06:15 timestamp. An interrupted file write could delay actual publication further.

The [real refresh](outlook.py) also verifies the exact requests, digests, units, forecast hours, coordinates and shared grid values. Distinct requested points may map to the same model point. In that case their wind series must agree. The [recovery guide](operations.md#interrupted-forecast-downloads) explains which files can be used offline.

## 20. What does a stricter rule cost?

A forecast suggests moving four times. All four destinations turn out to be calmer. Before declaring success, check how often **staying** left us at the windier place.

Try this with the [station replay](move_study.md). Run from the project root. Each row describes the same 22 three-day comparisons. Start at the station that was usually windier in October. Raise the minimum predicted improvement from zero to 2 mph.

```python
import csv

with open("research/summary/move_study.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

origin = "other"
cost = 1.0
for row in rows:
    if (row["group"], row["origin"], row["method"]) != ("all", origin, "land"):
        continue
    n = int(row["n"])
    moves = int(row["moves"])
    net = float(row["net_mph"])
    adjusted = net - cost * moves / n
    print("Above", row["margin_mph"], "mph",
          "helped", row["helped"], "hurt", row["hurt"], "missed", row["missed"],
          "net after cost", round(adjusted, 2))
```

The zero margin gave ten helpful moves and one harmful move. At 2 mph, four helped and none hurt. We avoided one mistake and gave up six helpful moves. We missed 16 chances for some wind relief. A tiny difference counts here even if you would never pack up for it.

The cost imagines that each move needs 1 mph of relief to be worth the effort. Divide the total cost by all 22 decisions because the average wind saving includes stays. Try `cost = 0` to reproduce the [figure](summary/move_study.svg). Then change `origin` to `"favorite"`. Why does the same rule look so different? The second run reuses the same observations. Never add the two sample sizes.

## 21. How much wind data can a passing window lack?

The [airport study](airport_screen.md) counted eight target hours per day. A three-day window passes if each day has six or more paired readings. So a window can pass with six readings missing. Imagine losing all six on one day instead. The same total now fails.

Try the two ways of handling a report at 15:45, halfway between 15:40 and 15:50. The first uses the earlier station reading. The second drops this airport report. Run from the project root with the [public table](summary/airport_matches.csv).

```python
import csv

with open("research/summary/airport_matches.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

for row in rows:
    passed = int(row["windows"])
    full = int(row["complete"])
    partial = passed - full
    failed = 16 - passed
    print(row["airport"], row["halfway"],
          "full", full, "partial", partial, "failed", failed)
```

With the earlier match, both pairs pass 15 windows. MMLP (La Paz) has one partial window and MMLT (Loreto) has twelve. What happens if you require twelve **complete** windows? Now try twelve **passing** windows and drop halfway reports. Look for a pair whose eligibility changes with the clock rule.

Each row reuses the same dates. The [figure](summary/airport_matches.svg) groups windows by coverage. We still need to check what period each wind reading represents before using it to evaluate a forecast.

## 22. When does zero backlog go out of date?

At 00:34 UTC on December 15, the archive had every eligible forecast. Two more runs became eligible before the next manual collection. Try this small reconstruction of those two records. Times are UTC. The six-hour allowance tells us when the collector can request a forecast. Only a receipt tells us when the forecast actually arrived.

```python
from datetime import datetime, timedelta

def clock(hour, minute=0, second=0):
    return datetime(2026, 12, 15, hour, minute, second)

received = {clock(0): clock(16, 47, 25), clock(6): clock(16, 47, 21)}
delay = timedelta(hours=6)

for now in [clock(0, 34), clock(6), clock(16, 47), clock(16, 47, 22), clock(16, 48)]:
    due = [start.hour for start, arrival in received.items()
           if start + delay <= now < arrival]
    print(now.time(), "missing issue hours", due)

for start, arrival in received.items():
    first_chance = start + delay
    targets = [start + timedelta(hours=h) for h in range(24)]
    elapsed = sum(first_chance < target <= arrival for target in targets)
    print(start.time(), "targets that passed during the wait", elapsed)
```

At 16:47:22 the 06 UTC run had arrived. The older 00 UTC run was still missing. Checking only the latest initialization would hide that gap.

The second loop counts ten hourly targets for the 00 run and four for the 06 run. All 34 stations had speed forecasts for these hours. That gives 476 forecast records across both runs. Some concern the same place and time. Why does a target exactly at receipt count as elapsed?

Use the [collection check](operations.md#is-collection-due) for the live archive. The example above only explains timing. It does not read the archive or start a download.

## 23. Which drive is worth taking?

Imagine two camps that pass the wind tests for the same three days. Neither requires backtracking. The forecast favors A, but its access road takes a long detour. You decide to check B as well. Use these invented numbers to test just the road distance and time lost to travel.

```python
def check(gain, road_km, extra_hours, first_day, setup):
    minimum_gain = 15 + 0.05 * road_km
    lost = sum(hour < setup for hour in first_day)
    remaining = extra_hours - lost
    passes = gain >= minimum_gain and remaining >= 3
    return minimum_gain, remaining, passes

# Daytime gain, one-way road km, extra hours over staying,
# and the start of every comfortable hour at the destination on day one
drives = {"A": (24, 195, 9, [9, 12, 14]),
          "B": (20, 90, 5, [9, 10, 14, 16])}

for name, inputs in drives.items():
    for setup in [12, 15]:
        print(name, setup, check(*inputs, setup))
```

A needs 24.75 Daytime points and offers 24. Even a noon setup leaves the drive too long. B needs 19.5 points and offers 20. Setting up by noon costs two comfortable hours, leaving exactly three extra hours over staying. A 3 PM setup costs another hour and tips the answer back to staying.

Try setting up at 2 PM. Which hour do you keep? The planner counts an hour if you are ready by its start. Then change A to 180 km. These are provisional preferences. You can use [Compare another drive](operations.md#compare-another-drive) to test a second trip without losing the first estimate.

## 24. Would another drive still qualify?

Start with the [weekly counts](summary/drives.csv). The same forecast appears under several assumptions. Select one set of assumptions before adding anything. Run this from the repository root.

```python
import csv
from pathlib import Path

with Path("research/summary/drives.csv").open(encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

mondays = [r for r in rows if r["starts"] == "mon" and r["radius_km"] == "100"
           and r["extra_km"] == "50" and r["setup"] == "12"]
assert len({r["week_utc"] for r in mondays}) == len(mondays) == 8

for key in ["origins", "move", "lead_pass", "another", "other_pass", "other_repeat", "only_other"]:
    print(key, sum(int(r[key]) for r in mondays))

for r in mondays:
    n = int(r["other_pass"])
    if n:
        print(r["week_utc"], "average extra hours before and after the update",
              int(r["other_net_hours"]) / n, int(r["recheck_net_hours"]) / n)
```

Seventeen opening forecasts favored moving. Eleven leading drives passed after travel. Two openings had another drive worth checking. How many of those two came from the six where the leading drive fell short? Look at `only_other`.

The October 26 drive went from twelve extra comfortable hours to seven. That still meets the three-hour minimum. Look at `recheck_road_only` to see which other test changed the decision. Keep the original count of passing alternatives as the denominator even if some fail later.

Now try a 200 km radius. How many alternative drives remained, and how often did their forecasts repeat across camps? Compare `other_pass` with `triples` in the [study](drive_study.md). The same starting camps appear at both radii.

## 25. Is a missing location a match?

The [coastal metadata table](summary/coastal_identity.csv) compares each weather chart with its own catalog entry. A blank gap means the chart gave no coordinates. A zero gap means both positions were available and agreed. Read from the project root.

```python
import csv
from pathlib import Path

with Path("research/summary/coastal_identity.csv").open(encoding="utf-8") as source:
    rows = list(csv.DictReader(source))

for row in rows:
    raw = row["chart_gap_km"]
    gap = float(raw) if raw else None
    print(row["channel"], gap, row["chart_location"])
    if gap is not None and row["nearby_groups"] == "different":
        print("Catalog near", row["catalog_nearest"])
        print("Chart near", row["chart_nearest"])
        print("Closest catalog channel to chart", row["chart_closest_channel"])
```

ENSB has a gap of 0.0 km, SNQL has 503.01 km and STRB has no chart position. What would happen if we replaced missing values with zero? We would turn an unanswered question into apparent agreement.

SNQL's chart falls near a different reference group. If we used that point to extract terrain or decide which stations to hold out together, the same measurements could enter a different geographic test. For now we can count simultaneous timestamps in the two archives and leave the instrument location unresolved. [Read the review](coastal_identity.md).

## 26. How old is a forecast downloaded an hour ago?

Suppose the van was offline most of the day. A midnight forecast finished downloading at 17 UTC. At 18 UTC, should the atlas suggest checking for an update? Try these example times with Python's standard library.

```python
from datetime import datetime, timedelta, timezone

run = datetime(2026, 12, 31, tzinfo=timezone.utc)
hour = timedelta(hours=1)
download = run + 17 * hour
next_check = run + 12 * hour + 6 * hour
cutoff = run + 24 * hour

for now in [download, next_check, cutoff]:
    run_age = (now - run) // hour
    file_age = (now - download) // hour
    if now >= cutoff:
        action = "pause comparisons"
    elif now >= next_check:
        action = "check for an update"
    else:
        action = "compare camps"
    print(now.isoformat(), run_age, file_age, action)
```

At 18 UTC the file is one hour old and the run is 18 hours old. The noon run has reached the six-hour waiting period. Only a successful download can confirm it is available. At midnight the file is seven hours old and the model run is 24 hours old, so comparisons pause.

Change the download to 16 UTC. Which output column changes? Try a noon run as well. The [atlas](operations.md#checking-a-saved-forecast) uses these same time differences across midnight and the new year. A recorded refresh failure pauses comparisons earlier.

## 27. When do two models agree outside their training range?

Two fitted models see the same hypothetical wind at the Ensenada port and dam. Each also sees a measure of the hills and ocean in the direction the wind comes from. If both models choose the same calmer site, how often were **all** those geographic inputs inside their training ranges?

Run this from the project root. The [first table](summary/contrast_summary.csv) counts wind directions. The [second](summary/contrast_outside.csv) breaks the range failures down by model, location and feature.

```python
import csv
from pathlib import Path

def read_counts(name):
    path = Path("research/summary") / ("contrast_" + name + ".csv")
    with path.open(encoding="utf-8") as source:
        return list(csv.DictReader(source))

for row in read_counts("summary"):
    agree = int(row["same_sign"])
    inside = int(row["nominal_in_range"])
    print(row["speed_mph"], "mph", agree, "agreements,", agree - inside, "outside")

for row in read_counts("outside"):
    if row["speed_mph"] == "10" and row["site"] == "port":
        print(row["fit"], "ocean outside", row["ocean_outside"], "of", row["sectors"])
```

At 10 mph, 14 of 15 agreements required extrapolation at the original coordinates. Dropping Cabo Pulmo from training changed the port’s ocean count from four to 14. These counts can overlap with failures at the dam. Adding them would double count some directions.

Try the same calculation using `joint` and `joint_in_range`. These require the same ordering even after shifting the coordinates and wind direction. Which speed still has cases left? Check the [figure](summary/contrast.svg). The [study](contrast.md) explains why agreement alone cannot tell us whether the models chose correctly.

## 28. Did all stations lose the same hours?

Imagine two stations with speed, direction and gust fields. A full research forecast needs leads 0 through 167, apart from an optional first gust. In this example each field is missing three hours. Is it the same three hours?

```python
fields = ("speed", "direction", "gust")
gaps = {(station, field): (165, 166, 167)
        for station in ("north", "south") for field in fields}

def consecutive_end(gaps):
    patterns = set(gaps.values())
    if len(patterns) != 1:
        return False
    hours = next(iter(patterns))
    return hours == tuple(range(hours[0], 168))

print(consecutive_end(gaps))
gaps["south", "gust"] = (162, 166, 167)
print(consecutive_end(gaps))
print(sum(len(hours) for hours in gaps.values()))
```

The total stays at 18 missing values, but the second answer changes to false. The [archive check](operations.md#incomplete-forecast-history) compares each recorded list and checks the station roster and fields before grouping errors.

In a real download, leads 73 through 167 were missing throughout the panel. Why are there 95 missing hours? Count both endpoints. If a later retry fills the gap, when could the complete forecast first have supported a decision? Use its actual successful receipt time.

## 29. When does the drive check end?

Suppose you saved a move for January 2. Your starting camp is one hour ahead of the destination. The planner counts daytime hours until 5 PM at each camp. What happens when the destination still has an hour of daylight in the planner but the starting camp has none?

```python
from datetime import datetime, timedelta, timezone

# Fixed offsets for this example only.
home = timezone(timedelta(hours=-7))
away = timezone(timedelta(hours=-8))
day = datetime(2027, 1, 2)
home_end = day.replace(hour=17, tzinfo=home)
away_end = day.replace(hour=17, tzinfo=away)
setup = day.replace(hour=16, minute=0, tzinfo=away)

for minute in (59, 60, 61):
    now = day.replace(hour=23, tzinfo=timezone.utc) + timedelta(minutes=minute)
    open_window = now <= setup and now < min(home_end, away_end)
    print(now.astimezone(home).strftime("%H:%M"),
          now.astimezone(away).strftime("%H:%M"), open_window)
```

At 16:59 at the starting camp the check is still possible. A minute later the destination clock reads 16:00. You have reached the assumed setup time, but the starting camp has reached 17:00, so the check closes. Python compares the two times using their UTC offsets. The atlas uses the local time zone for each site.

Try a setup hour of 15 and start the loop one hour earlier. At exactly 15:00 at the destination, the check is still possible. One minute later the setup assumption has passed. Neither clock tells you whether the van moved. The [saved plan](operations.md#reading-a-saved-plan-offline) keeps the remaining dates for review.

## 30. Can a wind change without changing the row count?

Imagine three hourly gusts in km/h. The first gust is missing. A cleaning step replaces it with a zero. Would a file checksum catch the change if the original download stayed intact?

```python
import hashlib
import json

download = b'{"gust_kmh": [null, 15.5, 21.0]}'
digest = hashlib.sha256(download).hexdigest()
expected = json.loads(download)["gust_kmh"]
stored = expected.copy()
stored[0] = 0

print("Same source file", hashlib.sha256(download).hexdigest() == digest)
print("Same number of rows", len(expected) == len(stored))
for lead, (source, row) in enumerate(zip(expected, stored, strict=True)):
    if source != row:
        print("Lead", lead, "source", source, "stored", row)
```

Both checks print `True`. The comparison finds the changed value at lead 0. A missing gust gives us no speed estimate. A zero reports a measurement or prediction of zero.

Try swapping the final two gusts instead. The average stays the same, but both hours are wrong. The [archive audit](operations.md#checking-forecast-values) keeps the time and station attached to every value. Even a perfect match tells us only that the saved rows reproduce the download. How accurate the forecast was requires independent observations.

## 31. How many starting camps gained a comparison?

Suppose one area already in the atlas has better evidence for free beach camping. How many more places could you start from and still have a second camp to compare? Read the [two catalog summaries](summary/beach_coverage.csv) from the project root with Python.

```python
import csv

with open("research/summary/beach_coverage.csv", encoding="utf-8") as file:
    rows = list(csv.DictReader(file))

for row in rows:
    if row["scope"] != "beach":
        continue
    total = int(row["origins"])
    compared = total - int(row["watch"])
    moves = int(row["move"])
    assert compared == int(row["stay"]) + moves
    print(row["catalog"], compared, "of", total, "compared,", moves, "moves")
```

The number with a comparison rises from 20 to 22 of the same 27 starts. A **watch** means there was no qualifying alternative. A **stay** means an alternative was available but the move test failed. Both new comparisons favored staying. We checked the individual transitions privately because identical totals can hide a different mix of decisions.

Change `"beach"` to `"free"`. The count stays at 23. The new beach evidence concerns an area that already qualified under the broader free filter. Both runs used the same forecast and dates, a 100 km straight-line radius and a different forecast cell for each alternative relative to the starting camp. These counts measure choices in the catalog. They cannot establish whether a drive was possible or a forecast was accurate.

## 32. How many camps share the top score?

Three cards can hide equally good options for two reasons. The atlas shows one card per forecast point and stops after three. Open the [score summary](summary/top_scores.csv) for the December 15, 2026 12 UTC forecast. Each row covers one local date, search and comfort measure with default preferences.

```python
import csv

with open("research/summary/top_scores.csv", encoding="utf-8") as file:
    rows = list(csv.DictReader(file))

for row in rows:
    if row["scope"] != "all" or row["metric"] != "daytime":
        continue
    camps = int(row["top_camps"])
    points = int(row["top_points"])
    shown = int(row["top_camps_on_cards"])
    print(row["local_date"], "tied" if camps > 1 else "one leader",
          "sharing a point beyond its first camp", camps - points,
          "points beyond the cards", points - shown)
```

On December 19 there are seven camps at 100 across six points. One extra camp shares a point and three more points fall beyond the cards. The [expanded list](operations.md#when-camps-tie) shows all seven. Try `"free_beach"` instead of `"all"`. On December 20 the two leaders use one forecast point. How many distinct predictions do those two camps contribute?

All seven dates come from one model run. Nearby camps can share the same wind series and consecutive days can share the same weather event. A score of 100 can include mild wind. It means the forecast met the chosen comfort thresholds or rounded up to full credit.

## 33. How late can we set up?

Imagine a two-day trip. Staying gives three comfortable hours in total. Moving needs at least two more. Assume the other tests pass. At the destination only some hours score 80 or better. These illustrative lists give their local start times on the travel day. The second number counts comfortable hours on the next day.

```python
for label, starts, tomorrow in [
    ("Saved", [9, 10, 11, 15], 3),
    ("Latest", [9, 10, 11, 12], 4),
]:
    gains = {}
    for ready in range(9, 18):
        today = sum(hour >= ready for hour in starts)
        gains[ready] = today + tomorrow - 3
    passing = [hour for hour, gain in gains.items() if gain >= 2]
    print(label, gains, "latest qualifying hour", max(passing, default=None))
```

The first forecast needs setup by 11 AM. At noon, only the 3 PM hour remains that day. With the next day included, moving gains one hour, below the two-hour minimum. In the updated example, noon works because the following day supplies four hours.

Change 11 to 14 in the saved list. Its cutoff moves to 2 PM even though the total number of comfortable hours stays the same. Try changing the next day's count to five. Even missing the whole first day now leaves enough time. The [planner](operations.md#check-before-leaving) uses the actual hours in each forecast and keeps the original decision.

For a real forecast replay, open the [comparison table](summary/setup_recheck.csv). Six settings went from `by_11` to `by_12`. Those six cases shared a single pair of forecast points. A larger number of ways to search does not give us more independent weather events.

## 34. Did the three-hour lead hold?

Imagine two beaches. One has 15 hours of wind at or below 9 mph and the other has 12. That's a three-hour lead. Now check six readings within each hour. If one of those 15 passing hours actually has only two passing readings, the lead shrinks to 2⅓ equivalent hours. The same beach wins, but the gap falls short.

How often did the [station study](sampling.md) see that kind of change? Run this in the public project folder.

```python
import csv

with open("research/summary/sampling_changes.csv", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        if row["panel"] != "six" or row["region"] != "all":
            continue
        if row["first"] != "nominal" or row["second"] != "forward":
            continue
        changed = sum(int(row[k]) for k in ("lost", "gained", "flipped"))
        net = int(row["second_leads"]) - int(row["first_leads"])
        print(row["support"], changed, "of", row["n"], "changed, net", net)
```

On the complete windows, the count of leads drops from 13 to 12. Subtraction alone suggests one change. Two leads disappeared and one appeared, so **three comparisons changed**. A flip would change which station was ahead by at least three hours while leaving the total count alone.

Try changing `"all"` to `"north"` and then `"south"`. Which region gained a lead? Compare only the first row from each run. The other rows reuse many of the same hours. A qualifying speed advantage is one part of a travel decision. Gusts, the drive and time spent setting up can still make staying the better choice.

## 35. Which reading was available?

Imagine a weather station reporting on a single 9 AM observation. The first file has no wind speed. The next file fills it in with zero. Later the provider corrects it to 12 km/h. Each file refers to the same 9 AM measurement. When could we have used each value?

```python
from datetime import datetime

def utc(hour):
    return datetime(2026, 12, 15, hour)  # All times in UTC for this example

received = [(utc(10), None), (utc(11), 0), (utc(12), 0), (utc(14), 12)]
versions = []
for receipt, speed in received:
    if not versions or speed != versions[-1][1]:
        versions.append((receipt, speed))

for cutoff in [10, 11, 12, 14, 15]:
    known = [speed for receipt, speed in versions if receipt < utc(cutoff)]
    print(cutoff, known[-1] if known else "no report yet")
```

At 10 the first file misses the strict cutoff. At 11 we have a report with missing speed. At noon the answer is zero. The noon repeat adds no version. Even at 14 the answer is still zero because the correction arrived exactly at the cutoff. At 15 we can use 12 km/h.

Try replacing `<` with `<=`. Which three answers change? Now change the noon report to 5 km/h. The archive needs another version even though the final answer stays at 12. The [observation audit](operations.md#checking-observation-history) checks this history for all three wind fields, including changes to gust or direction alone.

## 36. Does the first-day pick still win?

You want to spend three days at a free beach camp. Is the top pick for your arrival day still the best forecast for the whole stay? Use the [stay comparison](summary/stay_picks.csv) from the December 15, 2026 12 UTC forecast, with the atlas's default comfort settings.

```python
import csv

with open("research/summary/stay_picks.csv", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        if row["scope"] != "free_beach" or row["metric"] != "daytime":
            continue
        first = int(row["first_pick_stay_score"])
        stay = int(row["stay_pick_score"])
        hours = int(row["stay_pick_hours"]) - int(row["first_pick_hours"])
        print(row["start_date"], first, "vs", stay, "extra daytime hours at 80+", hours)
```

On December 20, the arrival day's top pick scores 100. Over three days it averages **74**, with 12 of 24 daytime hours at 80 or above. The top three-day pick averages **91** and offers 20 such hours. Even that camp's lowest day scores 78. Use the [lowest score link](operations.md#comparing-a-whole-stay) to see which hours pulled the average down.

Change the scope to `"all"` and check the last row. The three-day score rises to 95 and the gain reaches 11 hours. Would a longer drive or a camping fee change your choice?

Both columns compare the same dates. Each averages unrounded daily scores and rounds once for display. The two `low` columns give the lowest daily score at each pick. A `same_point` value of 1 means both picks used the same model point. When ranking by General, the hour counts still describe daytime. The five overlapping windows share a single forecast. These are potential hours before travel and setup. We have no measured comfort outcome for these camps.

## 37. How often did the first pick come back?

You chose a beach on Monday for a Friday through Sunday stay. By Tuesday, another forecast point leads. Would you change plans right away? Use the [weekly counts](summary/local_picks.csv) from the [weekend replay](local_picks.md) to see how often the first pick came back.

Run this from the project root. Each week appears four times. Keep the 100 km rows that count each distinct set of nearby forecast points once. Two camps can show the same set of alternatives.

```python
import csv

with open("research/summary/local_picks.csv", encoding="utf-8") as stream:
    weeks = [row for row in csv.DictReader(stream)
             if row["radius_km"] == "100" and row["weight"] == "sets"]

def total(column):
    return sum(int(week[column]) for week in weeks)

searches = total("n")
returned = total("returned")
different = total("last_different")
print("Stayed first", searches - returned - different)
print("Back in first by Thursday", returned)
print("Different point first on Thursday", different)
print("New leader offers 3+ extra daytime hours", total("last_gain_three"))
```

You should see **23, 20, 13 and 7**. The first three counts divide the 56 searches into separate groups. The fourth counts a benefit under Thursday’s forecast. Which group could those seven belong to? If two cards use the same forecast point, they have the same hours.

Change `"100"` to `"200"`. Why does the number of searches fall when the circle gets bigger? Look at `multiple` and `sets` in the first week. The same 15 centers have a choice, but more centers now see identical alternatives. These searches share weather. We still have only eight weekends.

## 38. How many nearby camps have different forecasts?

Imagine two free beach pins six kilometres apart. The forecast model gives both pins the same wind series. Would moving between them improve your forecast? Now imagine starting at a paid campground with a different forecast. Even one free beach could give you a comparison.

Use the [nearby counts](summary/nearby.csv) from the project root. Each row summarizes many searches. Keep one radius and one coast setting so you count each center once.

```python
import csv

with open("research/summary/nearby.csv", encoding="utf-8") as stream:
    groups = [row for row in csv.DictReader(stream)
              if row["radius_km"] == "100" and row["coasts"] == "both"]

def total(field):
    return sum(int(row[field]) for row in groups)

print("Starting camps", total("centers"))
print("Two or more beach pins", total("multi_pin"))
print("Two or more forecast points", total("multi_point"))
print("Different from the starting camp", total("different_from_center"))
assert total("multi_pin") - total("multi_point") == total("shared_only")
```

The counts are **27, 20, 17 and 22**. Three searches showed multiple pins sharing one forecast point. A single qualifying beach can add a comparison when the starting camp is outside the free beach filter.

Change `"both"` to `"same"`. How many searches lose the choice between two forecasts? Try adding `print(total("new_gain_3"), total("new_across_3"))` under both settings. The first count asks how many centers newly gained at least three comfortable hours in the latest forecast after widening the radius. The second counts how many of those gains were on the opposite coast. The [weekend results](nearby.md) leave travel time out. What else would you need before recommending a drive?

## 39. What changed the drive?

Suppose yesterday's forecast justified up to 135 km of driving. Today it justifies 100 km. The direct distance is under 100 km and your road estimate is 115 km. Check the estimate against yesterday's forecast, then the direct distance against today's. Both pass. What happens when you use today's forecast and the road estimate together?

Try the same comparison across [eight autumn weeks](trip_trial.md). Run this from the project root. The [weekly CSV](summary/trip_trial.csv) repeats the same starting camps under several assumptions. Filter to one scenario first. The CSV reader returns strings, even for numbers.

```python
import csv

with open("research/summary/trip_trial.csv", encoding="utf-8") as stream:
    weeks = [row for row in csv.DictReader(stream)
             if row["starts"] == "mon" and row["radius_km"] == "100"
             and row["extra_km"] == "50" and row["setup"] == "12"]

def total(field):
    return sum(int(row[field]) for row in weeks)

assert len(weeks) == 8
for field in ("move", "travel_pass", "weather_pass", "both_pass"):
    print(field, total(field))

failures = ("travel_only", "weather_only", "either", "joint_only")
assert total("move") == total("both_pass") + sum(total(k) for k in failures)
print("Failed only when combined", total("joint_only"))
print("Recovered on the next forecast", total("restored"))
```

The original forecast favored 17 moves. Eleven passed with the travel estimates alone, 12 with the forecast update alone and nine with both. You cannot add 11 and 12 to count trips because some passed both individual tests. Two failed only in combination. One failed the original travel test and recovered on the updated forecast.

Change `"50"` to `"100"` and run it again. Which pass count should stay fixed when only the detour changes? The estimates are hypothetical. To find out if moving paid off, what would you want to measure at the camp you left?

## 40. How many drives can we compare?

Imagine choosing between two beaches. A map gives you a road distance to one of them. You can test that drive against staying. Can you tell which of the two drives is shorter?

Use the [weekly counts](summary/road_choices.csv) from the project root. The same drives appear under multiple road and setup assumptions. Pick one setting before adding rows.

```python
import csv

def read_table(name):
    with open("research/summary/" + name + ".csv", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))

starts, profile = "mon", "roads"
weeks = [r for r in read_table("road_choices")
         if r["starts"] == starts and r["profile"] == profile and r["setup"] == "12"]

def total(field):
    return sum(int(r[field]) for r in weeks)

assert len(weeks) == 8
assert total("candidates") == total("unmatched") + total("disconnected") + total("mapped")
print("Wind choices and mapped choices", total("candidates"), total("mapped"))
print("Multiple choices and comparable drives", total("multiple"), total("comparable"))
if total("comparable"):
    print("Share with a shorter passing alternative retaining the hours",
          total("shorter_equal_hours") / total("comparable"))
else:
    print("No paired distances available")

support = next(r for r in read_table("road_support")
               if r["starts"] == starts and r["profile"] == profile)
assert total("mapped") == int(support["mapped_uses"])
print("Distinct trips and mapped trips", support["distinct"], support["mapped"])
```

The 22 wind choices included four mapped drives. The four starts with multiple choices had **zero** paired distances. A percentage here would divide by zero. Across the eight weeks, those four mapped drives covered only two distinct trips.

Change `"mon"` to `"tue-thu"`, then try `"include_tracks"` as the profile. Does adding a mapped drive give you a comparison between two destinations? The [study](road_choices.md) explains why an absent road length stays unknown.

## 41. Can we observe both ends of a drive?

A station may be near each endpoint and still tell us nothing about the difference. Count choices with coverage at both ends, then check how many have two separate instruments reporting at the same hours.

Run this from the repository root. The public [coverage table](summary/observation_gaps.csv) contains counts only.

```python
import csv

with open("research/summary/observation_gaps.csv", encoding="utf-8", newline="") as source:
    rows = list(csv.DictReader(source))

for row in rows:
    if row["starts"] != "mon" or row["radius_km"] != "10":
        continue
    neither, one, both, paired = (int(row[k]) for k in ("neither", "one", "both", "paired"))
    assert neither + one + both == int(row["choices"])
    assert paired <= both
    print("Match point", row["same_point"], "extra monitors allowed", row["budget"],
          "both ends", both, "paired", paired, "distinct trips", row["paired_distinct"])
```

At 10 km without the point requirement, three Monday choices had coverage at both ends. Zero had a valid pair. With matching points and two hypothetical monitors, four choices had a pair but they all described one trip. Change the filter to 25 km and look at the number of distinct trips. Why would a forecast error at a station 25 km away be a poor substitute for a campsite observation? See the [study](observation_gaps.md).

## 42. When did the wind pick up?

Imagine a windy afternoon starting at 1 PM. A forecast that first picks it up at 4 PM gets the day right but misses three hours. How often did the [station forecasts](spells.md) catch the start within one hour, and how many false calls did they make?

Run this from the repository root. The [public data](summary/spells.csv) count the first two consecutive sustained speeds above 9 mph on each station day. A reading exactly at 9 mph does not qualify.

```python
import csv

with open("research/summary/spells.csv", encoding="utf-8", newline="") as source:
    rows = list(csv.DictReader(source))

for row in rows:
    if (row["days"], row["panel"], row["reference"], row["subset"]) != ("1", "six", "nominal", "all"):
        continue
    events = int(row["observed"])
    quiet = int(row["n"]) - events
    on_time = int(row["within_one"])
    missed = int(row["missed"])
    false = int(row["false_call"])
    off_time = int(row["both"]) - on_time
    assert on_time + off_time + missed == events
    assert false + int(row["clear"]) == quiet
    print(row["method"], f"{on_time}/{events} within one hour", f"{false}/{quiet} false calls")
```

Unadjusted IFS caught nine starts within one hour and gave 13 false calls. Local bias correction caught 17 but also made 17 false calls. The first fraction counts only days with a spell. The second counts only days without one. Which mistake would cost you more on a day when you planned to leave camp?

Try changing `"nominal"` to `"matched_nominal"`, then to `"majority"` or `"unanimous"`. Those three use exactly the same 83 complete days. Does an unchanged count of well-timed starts mean that exactly the same days were predicted correctly? The [sampling comparison](spells.md#how-much-does-the-observation-clock-matter) checks the overlap.

## 43. Would a longer stay change the drive?

Open the atlas and compare three days with five. The roads haven't changed, but the forecast advantage can change. How many starts favored moving over both windows? How many favored moving only over five days?

Use the [paired counts](summary/map_shortcut_pairs.csv) and the [weekly table](summary/map_shortcuts.csv) from the repository root.

```python
import csv

def read_table(file):
    with open("research/summary/" + file, encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))

paired = read_table("map_shortcut_pairs.csv")
weekly = read_table("map_shortcuts.csv")
both = sum(int(r["same"]) + int(r["different"]) for r in paired)
print("Wind favors a move in both windows", both)

for days, field in [("3", "three_only"), ("5", "five_only")]:
    rows = [r for r in weekly if r["days"] == days]
    moves = sum(int(r["move"]) for r in rows)
    cautions = sum(int(r["lead_over"]) for r in rows)
    only = sum(int(r[field]) for r in paired)
    assert moves == both + only
    print(days, "days", moves, "moves", only, "unique to this window", cautions, "detour risks")
```

The wind favored a move in 22 openings under both windows. Five more favored moving only over five days. The first result counts decisions, even when the forecast favors a different destination. To count matching destinations instead, sum only the `same` column.

Try replacing `lead_over` with `wide_over` and `move` with `choices` in the weekly sums. Remove the assertion about openings for this variation. Why do eight over-cutoff choices correspond to only five flagged first picks over five days? Check the [study](shortcuts.md) before drawing conclusions about actual road distances.

## 44. How many trips depend on the same pins?

The [pin study](approaches.md) asks what would happen if we replaced an approximate location with a point on a nearby road. The point on the road may have nothing to do with the actual campsite. Our first question is whether it would even change the rounded request to the weather service.

Run this from the repository root. Each row in the [pair table](summary/approach_pairs.csv) already summarizes a group of trips.

```python
import csv

with open("research/summary/approach_pairs.csv", encoding="utf-8", newline="") as source:
    rows = list(csv.DictReader(source))

for row in rows:
    if row["days"] != "5" or row["starts"] != "all":
        continue
    total = int(row["n"])
    matched = int(row["both_1000"])
    changed = int(row["changed"])
    assert matched + int(row["missing"]) == total
    assert changed + int(row["same"]) == matched
    print(row["unit"], f"{changed} of {matched} matched", f"{total - matched} unknown")
```

For five days, 14 of 31 complete choices change a request. Group by unique starting camp and destination, keeping the direction, and three of ten complete trips change. The changed requests repeatedly involve the same pins. Only four of the 11 distinct trips even have a mapped road within 250 m of each pin.

Try `"3"` for duration and then `"mon"` for opening days. Which counts can be added across issues? Why would two different rounded requests still return identical wind speeds? See the [forecast point comparison](grid_choice.md).

## 45. Does a new request mean a new forecast?

The [overnight study](overnights.md) compares a beach pin and a place where someone actually camped. The weather service takes rounded coordinates and returns the forecast for a model point. Several coordinates can lead to one point.

Run this from the repository root. The [first table](summary/overnight_scores.csv) counts locations and forecasts. The [second](summary/overnight_openings.csv) counts decisions.

```python
import csv

def read_rows(name):
    with open(f"research/summary/overnight_{name}.csv", encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))

scores = read_rows("scores")
trips = read_rows("openings")
for s in scores:
    mode = s["mode"]
    print(mode, s["query_reports"], "changed requests from", s["reports"], "overnight reports")
    print(s["point_cases"], "different model points in", s["cases"], "forecast comparisons")
    row = next(t for t in trips if t["mode"] == mode and t["scenario"] == "both")
    assert int(row["unique_exposed"]) <= int(row["exposed"]) <= int(row["comparisons"])
    print(row["unique_changed"], "changed decisions in", row["unique_exposed"], "distinct openings")
```

An opening combines one starting camp with one forecast issue. With land selection there were 756 comparisons, but the altered camp could enter the decision in only 105. Some compared two reports for the same beach or tested multiple beaches from one starting camp. Counting each opening once leaves 77. Try replacing `"both"` with `"position"` or `"weather"`. Which comparison could still change if the provider returned identical winds at every pair of positions?

## 46. When does a reporting increment matter?

Two [La Paz stations](shared_cell.md) got the same forecast. The airport reported speed in whole knots. At the atlas defaults, a sustained speed above 9 mph costs more than 20 points even before gusts. Is 8 knots close enough to that boundary for half a knot to matter?

```python
import csv

for knots in (7.5, 8, 8.5):
    mph = knots * 1.852 / 1.609344
    print(knots, "knots =", round(mph, 2), "mph", "above cutoff" if mph > 9 else "within cutoff")

with open("research/summary/shared_diagnostics.csv", encoding="utf-8", newline="") as source:
    rows = list(csv.DictReader(source))
for row in rows:
    if row["subset"] != "all":
        continue
    pairs = int(row["paired"])
    split = int(row["straddles_9"])
    kept = int(row["robust_split_9"])
    print(row["clock"], f"{split}/{pairs} split at 9 mph", f"{kept}/{split} stayed split")
    print("Mean absolute gap error in mph", row["constant_mae"], "constant,", row["hour_mae"], "by hour")
```

Eight knots converts to about 9.21 mph. Dropping to 7.5 knots crosses the boundary. Of 151 scheduled matches, 48 had exactly one report above 9 mph. Only 30 of those 48 stayed split across the half-knot range. The second fraction uses the original splits as its denominator. The same-minute subset overlaps the first sample.

Try changing `"all"` to `"positive"` to exclude pairs with a zero at either station. Which local baseline has lower error on the scheduled pairs now? Both predictions were fixed before the exclusions. A change in which method leads can come from changing the sample alone.

## 47. Can rounding change the winning model?

Imagine two forecasts for the speed difference between an airport and a second station. The first predicts a tie and the second predicts 1 mph more at the airport. Suppose the reported speeds allow a gap anywhere from 0.2 to 0.8 mph. Both forecasts have to face the same possible gap.

```python
import csv

def difference(gap, method=1, reference=0):
    return abs(method - gap) - abs(reference - gap)

for gap in (0.2, 0.5, 0.8):
    print(gap, "mph gap gives a change in error of", round(difference(gap), 2))

with open("research/summary/reporting_errors.csv", encoding="utf-8", newline="") as source:
    rows = list(csv.DictReader(source))

for r in rows:
    if (r["clock"], r["subset"], r["mode"], r["targets"]) != ("scheduled", "all", "both_steps", "1"):
        continue
    if r["method"] == r["reference"]:
        continue
    low, high = float(r["difference_low"]), float(r["difference_high"])
    result = "lower error" if high < 0 else "higher error" if low > 0 else "order uncertain"
    print(r["method"], "vs", r["reference"], low, high, result)
```

For a gap of 0.2 mph, predicting 1 mph costs 0.6 mph more error than predicting zero. At 0.8 mph the same bet saves 0.6 mph. To find the extremes of the difference, try each endpoint and any prediction inside the interval. Subtracting each model's best error separately could give the models different weather.

In the [La Paz table](reporting.md), `both` means terrain and ocean exposure. `both_steps` allows for reporting increments at both stations. The local hourly gap has lower error than predicting a tie across that range for all 151 matches, but the smallest advantage is only about 0.002 mph. Replace `"scheduled"` with `"exact"` to repeat for the 95 same-minute matches. Does that conclusion survive? These limits describe the fixed sample. They cannot tell us how often the model would win in another season.

## 48. Can the station change the answer?

Suppose you have three wind readings for each hour. You predict how much stronger the wind will be at the airport than at one other station. Keep the airport and the prediction fixed. Change only which station you subtract. Could a model go from helping to hurting?

Use the [Loreto error table](summary/loreto_errors.csv). The two rows beginning with `triple_` for each method use exactly the same hours. `shared` predicts no difference. `hour` uses the average difference at that time of day in La Paz. Try predicting the sign of each change before running this.

```python
import csv

with open("research/summary/loreto_errors.csv", encoding="utf-8", newline="") as source:
    records = list(csv.DictReader(source))

for station, label in [("triple_esma", "Loreto"), ("triple_ema", "Bahía")]:
    results = {}
    for row in records:
        if row["pair"] != station or row["targets"] != "1":
            continue
        if row["clock"] == "scheduled" and row["issue"] == "all":
            results[row["method"]] = row
    basic, adjusted = results["shared"], results["hour"]
    assert basic["n"] == adjusted["n"]
    change = float(adjusted["mae"]) - float(basic["mae"])
    print(label, basic["n"], "hours", round(change, 2), "mph")
```

The change in mean absolute error is −0.83 mph against Loreto and +0.72 mph against Bahía. An adjustment that usually puts the airport ahead can help against one station and hurt against the other. Equal counts by themselves cannot tell you whether observations are paired. The [matching rule](loreto.md) is what makes that comparison possible.

Now replace `"scheduled"` with `"exact"`. How many hours survive? Does either conclusion change? Then compare `"constant"` with `"hour"` on those hours. What would you need to know about the instruments before using the better result to choose a beach?

## 49. What can a two-hour average hide?

A saved plan needs review when **both** consecutive hours lose at least 30 comfort points and each new score is below 40. Can you tell whether that happened just by looking at the average?

Start with two saved scores of 80. Compare an updated pair of 30 and 38 with a pair of 20 and 48. Predict which pair meets the test before running the code.

```python
import csv

saved = [80, 80]
for latest in ([30, 38], [20, 48]):
    qualifies = [old - new >= 30 and new < 40
                 for old, new in zip(saved, latest)]
    print(latest, "average", sum(latest) / 2, "review", all(qualifies))

with open("research/summary/warning_example.csv", encoding="utf-8") as source:
    for row in csv.DictReader(source):
        if int(row["qualifying_hours"]) == 2:
            print(row["hours_after_save"], "hours after saving, check the pair starting at",
                  row["start_local"], "AM")
```

Both averages are 34. The second pair fails because 48 is above the limit. The [autumn example](warning_study.md) reports the number of qualifying hours as well as the average. It shows why you can miss a later problem by checking only the first warning.

Now try counting *plans* instead of checks. The same person can reopen one decision many times. Use only the pooled row for each stay length. The two lengths share camps and weather.

```python
import csv

with open("research/summary/warning_plans.csv", encoding="utf-8") as source:
    for row in csv.DictReader(source):
        if row["week"] == "all":
            print(row["days"], "days", row["all_additional"], "of", row["later"],
                  "plans with a warning and follow-up")
```

Replace `"all_additional"` with `"next_additional"`. How much would you miss by checking just once? Compare `"later"` with `"all_opportunity"` too. A warning that keeps repeating will never enter the second count unless the original hours eventually pass or the test stops holding. Neither count tells us how windy it actually got.

## 50. How much notice survives a missed check?

The [missed-check replay](delay_study.md) deliberately skipped the first forecast that would have raised a warning. A later alert about different hours can arrive well before the original windy period. Is that the same as recovering the original warning?

From the project root, use Python to count the plans with a second opportunity. Leave out a first warning on the final scheduled check.

```python
import csv
from pathlib import Path

path = Path("research/summary/missed_check.csv")
with path.open(encoding="utf-8") as stream:
    for row in csv.DictReader(stream):
        if row["week"] != "all":
            continue
        n = int(row["warned"]) - int(row["censored"])
        early = int(row["early"])
        same = int(row["same"])
        assert n == early + int(row["at_or_after"]) + int(row["none"])
        assert early == same + int(row["overlap"]) + int(row["different"])
        print(row["days"], "days", early, "of", n, "early", same, "exact matches")
```

For five days, 39 of 63 got a warning before the original start. Nine had the same hours and test. If one shared hour is enough, add `overlap` to `same`. The answer becomes 29. This exercise changes what we count as a match. It cannot tell us how the weather turned out.

## 51. When would moving put us ahead?

Suppose the drive gives us two extra comfortable hours on day one. On day two staying gains those two hours back. We pull ahead again on day three. Which evening starts a lead that lasts?

```python
from itertools import accumulate

stay = [1, 4, 1]
move = [3, 2, 5]  # Already excludes time before setup.
balance = list(accumulate(m - s for s, m in zip(stay, move)))
print(balance)
lead = next((i + 1 for i in range(len(balance)) if min(balance[i:]) > 0), None)
print("First evening ahead for the rest of the trip", lead)
```

The running balance is `[2, 0, 4]`. The second evening is a tie. The lasting lead starts on day three. Change the final move value to zero. Now no day starts a lead that lasts.

Use the [autumn replay](lead_study.md) to compare setup times. Each row below starts with the same 27 proposals. The travel test can reject a different number at each setup time.

```python
from pathlib import Path
import csv

with Path("research/summary/hour_lead.csv").open(encoding="utf-8") as stream:
    for r in csv.DictReader(stream):
        if (r["week"], r["days"], r["road"]) == ("all", "5", "direct"):
            delayed = int(r["passed"]) - int(r["day_one"])
            print(r["setup"], "local", delayed, "of", r["passed"], "took more than a day")
```

Change `"direct"` to `"plus50"` for the assumed detour. A smaller count can mean fewer qualifying drives. Check the denominator before interpreting a difference.

## 52. Which model would you drive on?

Imagine each daylight hour has a 50% chance of meeting your wind limit here and a 70% chance at the next stop. Over five eight-hour days you expect 20 usable hours here. How much do you gain by moving?

```python
for setup in (9, 12, 15):
    lost = setup - 9
    gain = (40 - lost) * 0.70 - 40 * 0.50
    print(setup, round(gain, 1), gain >= 5)
```

At noon you gain 5.9 expected hours. At 3 PM you gain 3.8. The same forecast leads to different decisions. To fit a logistic regression on invented observations and run the same calculation with its probabilities, try this optional example with NumPy installed.

```sh
python research/local_hours.py --demo
```

Now try the [real station comparison](local_hours.md) with just Python. The Brier score measures how closely each forecast probability matched individual reports. Smaller is better. Sort by it, then check how many of the clear opportunities each model found.

```python
import csv
from pathlib import Path

def read_table(name, field, value):
    path = Path("research/summary") / f"local_hours_{name}.csv"
    with path.open(encoding="utf-8") as stream:
        return {r["method"]: r for r in csv.DictReader(stream)
                if r["period"] == "extension" and r[field] == value
                and r["issue"] == r["sector"] == r["donors"] == "all"}

skill = read_table("skill", "window", "day")
trips = read_table("travel", "setup", "12")
for model in sorted(skill, key=lambda k: float(skill[k]["brier"])):
    r = trips[model]
    print(model, skill[model]["brier"], r["met"], "of", r["opportunities"],
          "found in", r["calls"], "calls")
```

The first model, `clock`, made zero calls. The last, `local_offset`, found four opportunities in six calls. Check `short` and `unresolved` before counting the other two as mistakes. Change `"12"` to `"9"`. How many opportunities exist now? Which model needs past measurements at both ends of the drive?

## 53. How many weekend decisions changed?

On Tuesday, suppose 16 comparisons favor moving for Wednesday–Friday and 10 favor moving for Friday–Sunday. Did just six decisions change? The [date comparison](window_study.md) lets us track which starts qualified in each window.

```python
import csv
from pathlib import Path

with Path("research/summary/window_starts.csv").open(encoding="utf-8") as stream:
    row = next(r for r in csv.DictReader(stream)
               if r["week"] == "all" and r["opening"] == "tue")

earlier = int(row["early_only"])
later = int(row["later_only"])
both = int(row["same"]) + int(row["different"])
print("Earlier moves", earlier + both)
print("Later moves", later + both)
print("Switched between stay and move", earlier + later)
print("Changed destinations", row["different"])
```

Thirteen starts lost a move and seven gained one. Subtracting gives a net drop of six, while adding gives 20 decisions that flipped. Try `"thu"` in place of `"tue"`. Both windows have the same number of moves. Twelve decisions switched between stay and move and one switched destinations. The two windows share a forecast. They ask about different days.

## 54. What changed between noon and 3 PM?

Imagine a Friday departure. You can either stay or drive. How much of the advantage disappears if setup takes three extra hours? First hold setup at noon and change only the forecast. Then hold the forecast fixed and change only the setup hour.

```python
import csv
from pathlib import Path

with Path("research/summary/departure_hours.csv").open(encoding="utf-8") as stream:
    row = next(r for r in csv.DictReader(stream)
               if r["week"] == "all" and r["opening"] == "tue")

checked = int(row["checked"])
noon = int(row["saved_noon"]) - int(row["lost_update"]) + int(row["gained_update"])
three = noon - int(row["lost_at_15"])
print("Moves without a warning", checked)
print("Enough extra hours at noon", noon)
print("Enough extra hours at 3 PM", three)
assert noon == int(row["noon"])
assert three == int(row["kept_at_15"])
```

Nine moves cleared the three-hour minimum at noon. Two fell short by 3 PM. Switch to `"mon"` for a different pattern. One move lost its advantage on a forecast update and none lost it to the delay. Why does `prior_noon` give a different count? The [previous check](departure_study.md) could still compare full days and distance.

## 55. Why did two 100s sort differently?

Two locations display 100. One is the first wind pick. The other is on hold. Try the [locations list](operations.md#top-wind-picks) with three fictional scores.

```python
# Name, unrounded score, order within a tie
rows = [("First pick", 99.54, 0), ("Other camp", 99.63, 1), ("On hold", 100, 2)]

def list_order(row):
    name, score, priority = row
    displayed = int(score + 0.5)  # Atlas scores are nonnegative.
    return -displayed, priority

print("Using decimals", sorted(rows, key=lambda row: -row[1]))
print("Using the display", sorted(rows, key=list_order))
```

Python compares the first element of each tuple first. Only equal displayed scores reach the second element. Change both camp scores to 99.4. The location on hold moves above them in **Highest score**. It still cannot become a wind pick.

## 56. Would a sensor help us stay put?

At La Paz, two methods found the same number of worthwhile moves. Does it matter which method you use? Try the [one-sensor comparison](sensor.md) from the project root. It needs only the public CSV and Python.

```python
import csv
from pathlib import Path

with Path("research/summary/sensor_sensitivity.csv").open(encoding="utf8") as stream:
    origins = {(r["key"], r["method"]): r for r in csv.DictReader(stream)
               if r["group"] == "origin"}

start = "LA_PAZ"
for method in ("thursday", "recent"):
    row = origins[start, method]
    print(method, "calls", row["calls"], "hits", row["met"], "losses", row["loss"])

change = origins[start, "recent"]
print("Losing or small moves withdrawn", change["drop_short"])
print("Extra hours per start", round(float(change["delta_low"]), 2),
      "to", round(float(change["delta_high"]), 2))
```

Neither found a three-hour gain. The newer forecast alone suggested leaving four times and every one lost time. The adjustment suggested leaving once. The benefit came from avoiding three losses. Try `"CABOPULMO"` and then `"SAN_FELIPE"`. Look at `drop_met` to find a worthwhile move the adjustment would have missed. A shortfall means less than three extra hours. Some shortfalls still offer a small gain.

## 57. Which searches gained a first alternative?

The [beach audit](beach_change.md) added three camps. How many trips could now start with a choice that was missing before? Run this at the project root. A different forecast point gives us another forecast to compare. It might be windier.

```python
import csv
from pathlib import Path

with Path("research/summary/beach_change.csv").open(encoding="utf8") as stream:
    rows = list(csv.DictReader(stream))

for row in rows:
    if row["region"] != "all" or row["km"] != "100":
        continue
    first = int(row["other_after"]) - int(row["other_before"])
    extra = int(row["more_points"])
    missing = int(row["current_starts"]) - int(row["current_other"])
    print(row["fees"], "gained options", extra, "first alternative", first,
          "still missing across all current starts", missing)
```

Two of the original 27 starts gained free options. Both already had a different forecast point to compare. Subtraction counts first alternatives here because we checked that every old record and forecast stayed in place. If we also removed camps, a gain in one search could hide a loss in another. The last column answers a separate question about all 30 starts.

Change `"100"` to `"25"`. Which fee setting now helps two previously unserved starts? Try `"BC_Gulf"` instead of `"all"` to locate the change.

## 58. How many searches favored a move?

An empty search offers a wider radius and a change to the local filters when both find matches. If both pass the wind tests, we have two possible drives for one search. Use the [public replay](offers.md) to count each way.

```python
import csv
from pathlib import Path

with Path("research/summary/offers.csv").open(encoding="utf8") as stream:
    results = list(csv.DictReader(stream))

for row in results:
    if row["sample"] == "all_windows" and row["setup"] == "wind":
        wider = int(row["wider_only"])
        local = int(row["local_only"])
        both = int(row["both"])
        helped = wider + local + both
        print("Searches with a possible move", helped, "of", row["empty"])
        print("Qualifying options", helped + both)
        print("Distinct drives", row["unique_drives"])
        assert helped + int(row["neither"]) + int(row["unpaired"]) == int(row["empty"])
```

The answer is 40 searches, 49 options and seven distinct drives. Several stays cover the same weather at the same places. Try replacing `"wind"` with `"afternoon"` and printing `row["leads_losing_hours"]` inside the same block. How can the number of passing options stay the same when some lose time?

## 59. How many drives change when you avoid unpaved roads?

Suppose the van can handle an unpaved approach near a beach. The rest of the drive is another question. In the [national road study](rnc.md), some scenarios may lose the connection entirely. Why keep those separate from drives that exceed the distance cutoff?

```python
import csv
from pathlib import Path

with Path("research/summary/rnc.csv").open(encoding="utf8") as source:
    rows = list(csv.DictReader(source))

for row in rows:
    if row["sample"] != "all_windows" or row["offer"] != "wider":
        continue
    within = int(row["motor_within"])
    longer = int(row["new_over"])
    missing = int(row["lost"])
    retained = within - longer - missing
    print(row["radius_km"], "km around each pin")
    print("Still within cutoff", retained, "over", longer, "unknown", missing)
    assert retained == int(row["local_within"])
```

This subtraction works because removing links can never make the shortest distance shorter when the endpoint set can only shrink. The study checks that property for every trip. A missing link could reflect the endpoint, the graph or the surface rule. Assigning a distance to it would change the answer without evidence.

Change `"wider"` to `"local"` to examine the other button. Then compare `row["calls"]` with `row["pairs"]`. Why is the number of distinct drives smaller?

## 60. What changes when the pin moves?

Say you find three different links for the same reserve. One might mark the middle of the property, another a gate. If the map cannot find a road near one point, would you count that as a failed drive?

Open the [paired comparison](entry.md). For each stay the script checked all three references without changing its wind forecast. Each line below counts a stay once. Start with the surface rule that allows short unpaved approaches.

```python
import csv
from pathlib import Path

with Path("research/summary/entry_pairs.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

for row in rows:
    if row["sample"] != "all_windows" or row["mode"] != "local":
        continue
    complete = sum(int(row[k]) for k in ("all_within", "all_over", "split"))
    missing = int(row["partial"]) + int(row["none"])
    assert complete + missing == int(row["calls"])
    print(float(row["radius_km"]), "km", complete, "complete comparisons")
    print("Crossed cutoff with rounding down", row["any_split"])
    print("Crossed cutoff with nearest km", row["nearest_split"])
```

At 1 km there are zero complete comparisons. The two other links still yield lengths. At 3 km all 32 comparisons are complete and one crosses the cutoff with rounding down. That split disappears under the nearest-kilometre rule.

Try changing `"local"` to `"motor"`. Then look for the same rows in [the separate counts for each reference](summary/entry_refs.csv). If two references give the same number within the cutoff, can you tell whether they passed for the same stays? Pairing the results before counting answers that question.

## 61. Did the filter or the camp list change the decision?

Imagine that you ask for beaches at any price. The map shows paid beaches, but the drive preview still looks for free camps anywhere. You fix the filter and add two beaches. How much of the difference came from each change?

Start with the same 30 camps and forecast. The [replay](gulf.md) changes one thing at a time. A watch means no alternative qualified for comparison. A stay means an alternative was available and the gain was too small.

```python
import csv
from pathlib import Path

with Path("research/summary/gulf.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

sample = {r["case"]: r for r in rows if r["group"] == "original"
          and r["direction"] == "either" and r["period"] == "first_five"}

for before, after in [("legacy", "corrected"), ("corrected", "expanded")]:
    earlier, later = sample[before], sample[after]
    more = int(later["comparison_added"]) - int(later["comparison_lost"])
    moves = int(later["move_added"]) - int(later["move_lost"])
    assert more == int(earlier["watches"]) - int(later["watches"])
    assert moves == int(later["moves"]) - int(earlier["moves"])
    print(after, "additional comparisons", more, "additional moves", moves)
```

For the first five days the filter gives five starts a first comparison and adds one wind pick for moving. The extra beaches add no moves. Change `"first_five"` to `"all_windows"`. Now the two additions yield four more moves. Compare `moves` with `drives` in the CSV. A three-day stay and a four-day stay can favor the very same drive.

Finally, try `"BC_Gulf"` with `"north"` and then `"south"`. The options are the same. Which travel direction makes a new beach worth considering under this forecast?

## 62. How many places does a marker represent?

The same marina can host several dive centers. At peninsula scale even businesses in different towns can share one blue mask. Zoom in and the count changes. How many records are actually in the file?

From the project root, use the [local layer](places.md) if available. The small example below also works without a private atlas.

```python
from collections import Counter
from pathlib import Path
import json

path = Path("data/sites/atlas-diving.json")
if path.exists():
    centers = json.loads(path.read_bytes())["data"]["items"]
else:
    centers = [{"area": "Bay"}, {"area": "Bay"}, {"area": "Port"}]

counts = Counter(row["area"] for row in centers)
print(len(centers), "listings in", len(counts), "areas")
print(counts.most_common(3))
assert sum(counts.values()) == len(centers)
```

The example has three listings in two areas. The December snapshot has 73 listings in 16 areas. Area names group records geographically. The map groups them by distance on the screen. Try **Fit**, then zoom in twice. Which numbers should stay the same?

## 63. How many drives would a detour change?

Suppose the same beach looks promising for a three-day stay and a five-day stay. An extra 25 km could change both recommendations. How many different drives would you need to check?

Run this from the project root. It uses the public [distance comparison](summary/road_margin.csv). Each row holds the counts for one set of map and travel assumptions.

```python
import csv

with open("research/summary/road_margin.csv", encoding="utf8", newline="") as f:
    rows = list(csv.DictReader(f))

for row in rows:
    if (row["network"], row["radius"], row["rounding"], row["sample"]) != (
        "local", "1", "ceil", "all_windows"
    ):
        continue
    passed = int(row["within_0"])
    unknown = sum(int(row[k]) for k in ("endpoint", "disconnected", "missing"))
    assert passed + int(row["over"]) + unknown == int(row["calls"])
    changes = passed - int(row["within_25"])
    print(row["direction"], changes, "changed picks on",
          row["lost_drives_25"], "drives,", unknown, "unknown distances")
```

Both **either** and **south** lose two picks. They cover two drives for either direction and one drive for southbound travel. The same drive can still qualify for other dates.

Now change `"local"` to `"paved"`. Four either-way picks have no usable endpoint under that rule. Why would subtracting `within_25` from `calls` make the detour seem more important than it was? [Check the explanation](road_margin.md#why-the-distance-source-matters).

## 64. What would we miss by waiting for agreement?

A drive qualifies today. The last forecast fell short for the same dates. If we insist on two consecutive passes, how often will we give up a move that still qualifies at the next update?

Read the public [forecast comparison](summary/repeat.csv) from the project root. The `repeat` group passed on the previous and current runs. The `new` group only just qualified. Both groups require a follow-up before either camp reaches midnight on the first travel date.

```python
import csv

with open("research/summary/repeat.csv", encoding="utf8", newline="") as f:
    rows = list(csv.DictReader(f))

row, = [r for r in rows if r["scope"] == "free"
        and r["first_day"] == "1" and r["middle_utc"] == "all"]
counts = {k: int(v) for k, v in row.items() if v.isdigit()}
assert counts["moves"] == counts["repeat"] + counts["new"] + counts["unavailable"]
print("No answer in time", counts["unavailable"])
print("Next-run losses filtered out", counts["new_lost"])
print("Next-run passes also filtered out", counts["new_retained"])
```

Eight moves have no timely follow-up. A two-run rule removes two moves that soon fall short and two that still pass. Change `"1"` to `"2"` to start a day later. How does the trade-off change? Those searches cover different travel dates. [Read the comparison](repeat.md) before deciding what agreement can tell you about wind at a campsite.

## 65. What did the cache miss?

Suppose we only study the forecasts that arrived during the trip. Would we describe the same weather changes if we could also retrieve the missing runs later? The [public table](summary/cache_changes.csv) separates those samples. Each pair compares two adjacent forecasts over the same five dates. One window represents one distinct model point and local clock in that pair.

```python
import csv

with open("research/summary/cache_changes.csv", encoding="utf8", newline="") as f:
    sample = {row["sample"]: row for row in csv.DictReader(f) if row["later_utc"] == "all"}

def counts(group):
    row = sample[group]
    return int(row["daily_drops"]), int(row["point_windows"])

a, n = counts("original")
b, m = counts("historical")
assert (a + b, n + m) == counts("combined")
print(f"Original files only {a / n:.1%}")
print(f"At least one late file {b / m:.1%}")
print(f"All windows {(a + b) / (n + m):.1%}")
```

The combined rate is 18.4%. The first two groups have different numbers of windows, so add the counts before dividing. Try `"00"` and `"12"` separately. Would we have seen these changes on the road? Read the [receipt timeline](cache.md#two-kinds-of-gap) to see why a model run and a timely download are different things.

## 66. When would a manual download help?

Suppose you can get online once a day. Start with the [public results](summary/daylight_gap.csv). Each row uses one local check time. The `none` row shows the original gaps.

```python
import csv

with open("research/summary/daylight_gap.csv", encoding="utf8", newline="") as f:
    rows = list(csv.DictReader(f))

for state in ("BC", "BCS"):
    checks = {r["local_hour"]: r for r in rows if r["state"] == state}
    lost = int(checks["none"]["missing_s"])
    morning = checks["9"]
    gain = lost - int(morning["missing_s"])
    assert gain == int(morning["restored_s"])
    print(state, round(gain / 3600, 1), "hours restored,", morning["downloads"], "downloads")
```

The 9 AM scenario restores 27.7 hours in BC and 33.4 hours in BCS if every attempt succeeds. Try `"12"` and `"16"`. Why does the morning option still leave gaps on six dates in BC? Hint — convert midnight UTC to local time. Then [check the explanation](daylight_gap.md#would-a-manual-check-have-helped).

## 67. When does road surface change the answer?

Imagine a wind pick across the peninsula. Would the gain cover a longer journey if you limited unpaved rural roads to the approaches? Read the [public counts](summary/crossing.csv) from the project root. Select one radius for the camp search and one for matching each pin to a road.

```python
import csv

with open("research/summary/crossing.csv", encoding="utf8", newline="") as f:
    rows = list(csv.DictReader(f))

def counts(search, pin):
    row = next(r for r in rows if int(r["radius_km"]) == search and int(r["endpoint_km"]) == pin)
    outcomes = ["within", "surface", "over", "partial", "missing"]
    assert sum(int(row[k]) for k in outcomes) == int(row["crossings"])
    print(row["crossings"], "opposite-coast picks across", row["drives"], "drives")
    print(row["surface"], "picks depend on surface. Distinct drives affected", row["surface_drives"])
    print(row["missing"], "without a broader distance")

counts(100, 1)
counts(300, 1)
counts(300, 3)
```

At 100 km, two picks depended on the surface rule. They involved one drive. At 300 km, six picks lacked a distance in the first test. Where did those six go when the pin radius increased? The [comparison](crossing.md#why-the-search-radius-matters) explains why adding the rows would count some trips more than once.

## 69. Do two models recommend the same moves?

The direction model and the model with an extra upwind feature each suggested five moves. How many times would you have driven somewhere different if you switched models? Use the public [travel table](summary/upwind_travel.csv) from the project root. Each start is a choice between one destination and staying put.

```python
import csv

with open("research/summary/upwind_travel.csv", encoding="utf8", newline="") as f:
    rows = list(csv.DictReader(f))

def compare(setup):
    matches = {r["method"]: r for r in rows
               if r["period"] == "pooled" and r["sector"] == "all"
               and r["donors"] == "all" and int(r["setup"]) == setup}
    direction, upwind = matches["direction"], matches["contrast"]
    shared = int(upwind["also_direction"])
    dropped = int(direction["calls"]) - shared
    added = int(upwind["calls"]) - shared
    print(setup, "shared moves", shared, "dropped", dropped, "added", added)
    print("Decisions changed", dropped + added, "out of", upwind["starts"])
    print("Clear gains found", direction["met"], "versus", upwind["met"])

compare(12)
```

Three moves were shared, two dropped out and two were added. Four of 40 decisions changed. Each model found two definite gains of at least five equivalent hours. Equal totals can hide different advice.

Try `compare(9)` and `compare(15)`. Does an earlier setup change which model finds more gains? Check the shortfalls too. The [study](upwind.md) explains why these results cannot establish the value of a move to an unmeasured beach.

## 71. How often do the maps disagree?

Imagine seeing a strong difference between the upwind water at your pin and at the model point. How often would a second shoreline map change that label? The answer depends on whether you count all directions or just those where either map shows a strong contrast.

Run this from the project root using only the public [direction counts](summary/shore_pair_sectors.csv).

```python
import csv

with open("research/summary/shore_pair_sectors.csv", newline="", encoding="utf8") as f:
    for row in csv.DictReader(f):
        paired = int(row["paired"])
        either = paired - int(row["neither"])
        changed = int(row["changed"])
        assert either == int(row["same_strong"]) + changed
        print(row["km"], "km", f"{changed / paired:.1%} of all paired directions",
              f"{changed / either:.1%} of those flagged by either map")
```

At 10 km the two answers are 2.0% and 15.7%. Both count the same 20 differences. For the second fraction, you removed 865 cases where neither map raised a flag. Which fraction would you choose to describe the stability of an alert?

Try the first kilometre. Then look up `changed_from_global` for `local_contrast` in the [travel table](summary/shore_pair_travel.csv). The shoreline check counts directions at camps. The travel test counts decisions between stations on specific dates. Neither percentage gives the probability of a windy day.

## 72. When does a regional star depend on one guide?

Imagine two nearby camps. A publisher recommends one of them in two articles. Should that count twice? Run this small example in Python from the repository root.

```python
import sys
sys.path.insert(0, "research")
from outings import favorites

places = {("camp", "a"): ("A", 28), ("camp", "b"): ("B", 28)}
articles = [("Bay", ["a"]), ("Bay", ["a"]), ("Coast", ["a", "b"]), ("Trail", ["b"])]
guides = [
    dict(activity="camp", publisher=pub, url=f"https://{pub}.example/{i}", picks=picks)
    for i, (pub, picks) in enumerate(articles)
]
for omit in [None, "Bay", "Coast", "Trail"]:
    sample = [g for g in guides if g["publisher"] != omit]
    print(omit, [(r["name"], len(r["sources"])) for r in favorites(places, sample)])
```

The first result is a tie. Removing Coast takes both camps below the two-publisher minimum. Try adding a new independent guide for A. Does A keep a star when you drop any single publisher? Count a shared lead as keeping the star.

In the [regional review](outings.md), nine of 19 picks kept a star through every omission. This tests sensitivity to the guide sample. To learn how many people actually visit, you would need different data.

## 73. What changes when a beach is unavailable?

Suppose a driver rules out an uncertain parking area. How many proposed moves would lose their destination, and how many would have a replacement? Start Python in the project root. This example uses the public [grouped results](summary/parking.csv).

```python
import csv

with open("research/summary/parking.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

for row in rows:
    if row["issue"] != "all" or row["scope"] != "beach":
        continue
    moves = int(row["moves"])
    affected = int(row["affected"])
    outcomes = [int(row[key]) for key in ("replacements", "stay", "watch")]
    assert sum(outcomes) == affected
    print(row["screen"], f"{affected} of {moves} moves", outcomes)
```

The `area` row shows one affected move out of 25. Its outcome is `watch`, meaning no comparison remained. The other 487 searches never proposed moving. Which denominator would you choose to answer a driver who already has a move in mind?

Change `"beach"` to `"beach_all"` for beaches at any price. In the `either` row, seven of ten affected moves had replacements and three became stays. Compare `affected` with `drives`. How could ten selections involve only four drives? The [replay](parking.md) used overlapping dates. Summing rows across scenarios would count some of the same decisions repeatedly.

## 74. Which limit did the drive exceed?

A beach is 85 km away in a straight line. You expect to drive 130 km, and the forecast gain justifies up to 160 km. Would you see this camp in a 100 km search? Would the road distance alone rule it out?

The atlas uses a circle to search and the expected wind gain to check a drive. In this example the beach is inside the circle. The drive is longer than the search radius and still passes the wind cutoff.

Run this code from the repository root. The [public table](summary/reach.csv) separates opposite coasts from the other trips, so you can add those two groups within a single test.

```python
import csv

with open("research/summary/reach.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

selected = [r for r in rows if r["scope"] == "beach"
            and r["endpoint_km"] == "1" and r["mode"] == "local"]

def total(column):
    return sum(int(r[column]) for r in selected)

longer = total("over_radius") + total("over_both")
too_far = total("over_cutoff") + total("over_both")
unknown = total("endpoint") + total("disconnected")
assert total("moves") == total("road_pass") + too_far + unknown
print(total("moves"), longer, too_far, unknown)
```

Expect `25 21 2 1`. The two drives that failed the wind cutoff are already in the 21 longer selections. How many longer selections still passed? Switch the scope to `"beach_all"`. Now one selection fails the wind cutoff while still within 100 km. Why would adding up every row in the file count the same weather many times? See the [road study](reach.md).

## 75. Did a backup still qualify?

Imagine checking nine alternative camps again 12 hours later. Only two have a new forecast in time. If both fall short, how many backups do you know failed? How many remain unknown?

Run this example from the project root using the [public comparison table](summary/backup.csv). It selects one road assumption and one setup time per group.

```python
import csv

with open("research/summary/backup.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

for row in rows:
    settings = row["endpoint_km"], row["mode"], row["setup"], row["rounding"]
    if settings != ("1", "local", "12", "floor"):
        continue
    checked = int(row["pass"]) + int(row["fail"])
    unknown = sum(int(row[k]) for k in ("missing", "late", "incomparable"))
    assert checked + unknown == int(row["alternative"])
    rate = f"{int(row['pass']) / checked:.0%}" if checked else "no comparison"
    print(row["group"], checked, "checked,", unknown, "unknown,", rate)
```

For December beaches at any price (`beach_all`), both checked backups failed. Seven remain unknown. For free beaches (`beach`), no backup had a usable recheck. Why would reporting 0% for both groups be misleading? Change `"local"` to `"motor"` and see whether you still have the same number of checks. The [study](backup.md) explains which travel assumptions changed.

## 76. What would we give up by staying?

Suppose we skip a drive whenever making it 1 mph calmer here and 1 mph windier there takes away the predicted advantage. We could avoid a loss. We could also give up a good afternoon. Which happened more often?

Run this from the project root with the [station comparison](summary/split_stations.csv). Each setup time reuses the same 40 starts. `base` follows the original forecast. `split` requires the move to pass the extra check too.

```python
import csv

with open("research/summary/split_stations.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

for hour in ("9", "12", "15"):
    results = {
        r["rule"]: r for r in rows
        if r["thursday"] == r["sector"] == "all"
        and r["method"] == "thursday" and r["setup"] == hour
    }
    before, after = results["base"], results["split"]
    avoided = int(before["loss"]) - int(after["loss"])
    missed = int(before["met"]) - int(after["met"])
    change = float(after["delta_low"]), float(after["delta_high"])
    print(hour, "h | avoided losses", avoided, "| missed gains", missed, "| hours", change)
```

At noon expect two losses avoided and one good move missed. At 9 AM you still avoid two losses but miss four good moves. The final numbers bound the change in equivalent hours per start. Missing station reports explain the range. Why can we ignore a missing reading when both rules make the same choice?

Change the method from `"thursday"` to `"scaled"` to try the [local correction](sensor.md). At noon the range now includes zero. The [study](split_wind.md) explains why counting moves alone misses part of the trade-off.

## 77. Would we gain a day outside?

Two camps each offer four comfortable hours. One has those hours at 9, 11, 1 and 3. The other has them from 1 to 5. Only the second lets you sit outside for two hours together. Does moving give us more days like that? Would the next forecast say the same thing?

Use the [public counts](summary/stretches.csv) from the project root. Select one setup time and one stay length so we count each comparison once.

```python
import csv

setup = "12"
with open("research/summary/stretches.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

row, = [
    r for r in rows
    if (r["days"], r["week"], r["setup"], r["road"], r["min_hours"])
       == ("5", "all", setup, "direct", "2")
]

gained = int(row["more"])
both = int(row["next_both"])
days_only = int(row["next_days_only"])
lost_day = int(row["next_pass_only"]) + int(row["next_neither"])
assert gained == both + days_only + lost_day
print("Gained a day", gained, "of", row["passed"])
print("Kept the extra day", both + days_only)
print("Kept the extra day and passed the drive tests", both)
```

Expect 22 of 27, then 19, then 13. Change `setup` to `"17"`. Why does the number of moves you start with change? Check `row["swap"]` to find how often staying and moving have the same number of qualifying days on different dates. The [example trip](stretches.md) shows how extra hours can come with fewer days.

## 78. Did we change our minds?

Three methods each recommend five moves. Are they the same five? Imagine one method chooses Tuesday and another chooses Friday. Each recommends one move, but they disagree on two choices.

In the [station experiment](two_hours.md), a move needs to add a day with two hours outside. Use the [trip table](summary/two_hours_drives.csv) from the project root. Filter to noon setup and the pooled rows for one period. The table already compares each individual choice with the raw forecast in `changed_vs_raw`.

```python
import csv

period = "extension"
with open("research/summary/two_hours_drives.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

print("Method, moves, gained a day, lost days, choices changed")
for r in rows:
    if r["period"] != period or r["setup"] != "12":
        continue
    if not (r["issue"] == r["sector"] == r["donors"] == "all"):
        continue
    if r["method"] in ("raw", "clock", "geography"):
        print(r["method"], r["calls"], r["met"], r["loss"], r["changed_vs_raw"])
```

Expect five moves and two gains for all three. The speed and time model (`clock`) agrees with every raw choice. Adding direction and exposure (`geography`) changes four choices. Since the total is still five moves, two moves must have dropped out and two others taken their place. The fifth geography move could have tied or lost a day because some reports are missing.

Change `period` to `"development"` for the earlier weeks. Which method now catches four gains? Does the speed and time model still agree with every raw choice?

## 79. Are these the same points?

A CSV and a GeoJSON file might show the same places in different orders. Counting all their rows together could double the apparent number of leads. Try this invented example from the repository root. The [importer](map_leads.py) puts the CSV latitude and longitude into GeoJSON order before comparing.

```python
import sys
sys.path.insert(0, "research")
from map_leads import from_csv, from_geo, indexed

csv_data = b"""kind,latitude,longitude,status,camp_positions,radius_km,span_km
camp_group,28,-114,unverified,5,0.9,1.4
"""
geo_data = b"""{"type":"FeatureCollection","features":[
  {"type":"Feature","geometry":{"type":"Point","coordinates":[-114,28]},
   "properties":{"kind":"camp_group","status":"unverified",
                 "camp_positions":5,"radius_km":0.9,"span_km":1.4}}
]}"""

first = indexed(from_csv(csv_data))
second = indexed(from_geo(geo_data))
print("Same places and details", first == second)
print("Area markers", len(first))
print("Reported positions", sum(r["camp_positions"] for r in first.values()))
```

Expect `True`, one area marker and five reported positions. Change only the GeoJSON count to six. The center is identical, but the reports disagree. Which number would you use? The [atlas](operations.md#unverified-camp-leads-and-water-points) keeps the previous import until the exports agree. Agreement checks the transfer between files. Overnight access still needs separate evidence.

## 80. How much do we download again?

Suppose you receive the first group of forecast points and then lose the connection. When you retry, how much smaller is the request if the first group is still usable?

The [public table](summary/weather_retry.csv) has one row for each original forecast in the [replay](operations.md#how-much-did-a-retry-request). Run this from the project root. The CSV reader gives us strings, so convert the counts to integers before adding.

```python
import csv

with open("research/summary/weather_retry.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

for r in rows:
    assert int(r["points"]) == int(r["reused_points"]) + int(r["retry_points"])

full = sum(int(r["full_bytes"]) for r in rows)
retry = sum(int(r["retry_bytes"]) for r in rows)
print(len(rows), "retries")
print(full - retry, "bytes avoided")
print(f"{1 - retry / full:.1%} smaller on retry")
```

Expect 16 retries, 4,668,980 bytes avoided and 64.6% smaller response bodies. This counts uncompressed JSON. If the first group itself failed, what would you substitute for `retry`? Try `retry = full` before the print statements.

## 81. Would we keep the time?

Imagine we chose 9 AM for two hours outside. A new forecast favors the afternoon, but 9 AM still qualifies. The [Retain rule](start_update.md) keeps 9 AM. If it no longer qualifies, we look for another start. How often did the changes help?

Run this from the repository root. A gain can come from switching out of a windy time (`helped`) or adding an outing that worked (`added_good`). Count the opposite changes too. The file contains totals and smaller groups, so choose just the totals for each setup hour.

```python
import csv

period = "extension"
with open("research/summary/start_update.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

for r in rows:
    if r["period"] != period or r["method"] != "retain":
        continue
    if r["issue"] != "all" or r["sector"] != "all":
        continue

    gains = int(r["helped"]) + int(r["added_good"])
    losses = int(r["hurt"]) + int(r["lost_good"])
    net = gains - losses
    assert int(r["gain_low"]) == net == int(r["gain_high"])
    print(r["setup"], gains, losses, net)
```

Expect `9 3 0 3` and `12 2 2 0`. At noon, zero hides two gains and two losses. The assertion works because the unresolved outings in these rows kept the same time. A missing observation at a changed time could leave a range of possible answers.

Try `period = "development"` for the three earlier weeks. Which setup time gained more then?

## 82. Would the other tab suggest the same camp?

Imagine one atlas tab showing yesterday's forecast and another with an update. Each suggests twelve moves across the [same set of searches](shared_wind.md). Does that mean they agree?

From the repository root, count decisions that changed. The CSV has one total row followed by one row for each pair of forecast times. Skip the total when adding the pairs.

```python
import csv

with open("research/summary/shared_wind.csv", encoding="utf-8") as f:
    total, *pairs = csv.DictReader(f)

def count(column):
    result = sum(int(row[column]) for row in pairs if row["status"] == "overlap")
    assert result == int(total[column])
    return result

changed = count("added") + count("withdrawn") + count("redirected")
print("Suggested moves before and after", count("old_move"), count("new_move"))
print("Different destinations", changed, "out of", count("searches"))
print("Wind warnings at unchanged destinations", count("warnings_same_target"))
```

Expect 12 moves each, four changed destinations in 288 comparisons and 73 warnings at unchanged destinations. Two new moves offset two withdrawn moves. A different destination on a move that still qualifies would count once under `redirected`.

Try `print(count("distinct_warnings"), count("distinct_windows"))`. What changes when you count each forecast point and set of local dates just once per update?

## 83. Do both maps agree about the same spots?

Imagine wind coming from the north. For each possible parking spot, we sample twelve points to the north and count how many fall in water on each map. The two numbers in each tuple describe the **same spot**. These are invented examples for the [area check](operations.md#area-check).

```python
def contrast(spots):
    mostly_water = [name for name, counts in spots.items() if min(counts) >= 9]
    mostly_land = [name for name, counts in spots.items() if max(counts) <= 3]
    return bool(mostly_water and mostly_land)

print(contrast({"A": (10, 2), "B": (1, 9)}))
print(contrast({"A": (10, 9), "B": (1, 2)}))
```

Expect `False` followed by `True`. In the first example the maps disagree about which spot faces water. In the second they both put at least nine of twelve samples over water at A and at most three at B.

Change the second example to `"A": (10, 8)`. That single sample removes the highlight. This tells us how sensitive the rule is near a cutoff. It does not tell us how fast the wind blows.

## 84. What does a nearby pin tell us?

A park advertises paid stays. Its map pin is inside a circle of anonymous camping reports. Does that explain the reports? Try these invented distances in kilometres.

```python
radius = 0.8
reports = [
    ("Park listing", 0.35, "paid stays"),
    ("Surf gate", 0.77, "day access"),
    ("Campground", 0.84, "free stays"),
]
inside = [row for row in reports if row[1] <= radius]
print([name for name, km, evidence in inside])
print([name for name, km, evidence in inside if evidence == "free stays"])
```

Expect the park and gate in the first list and an empty second list. Change the radius to `0.9`. The third place now appears in both lists. Did anyone change their fees?

A larger circle changes which places we should check. A report about one place still applies only there. The [area check](operations.md#area-check) keeps these notes separate from recommendations. To see how the real distances are calculated, follow the call to `distance` in [lead_evidence.py](lead_evidence.py). GeoJSON gives longitude first. The distance function takes latitude first.

## 85. Which forecast came first?

Imagine you check in at 11:30 AM. The 11 AM forecast value is the one we want to compare with how you feel. Two issues cover that hour. Their download times are different. Assume both files are otherwise usable and all three times are on the same clock.

```python
from datetime import datetime

save = datetime.fromisoformat("2026-12-20T11:30:00-08:00")
start = save.replace(minute=0, second=0)
receipts = [
    datetime.fromisoformat("2026-12-20T07:40:00-08:00"),
    datetime.fromisoformat("2026-12-20T11:03:00-08:00"),
]
early = [t for t in receipts if t < start]
print(max(early, default=None))
```

Expect 7:40 AM. The second issue arrived before you checked in, but part of the forecast hour had already passed. Change 11:03 to 11:00 and then to 10:59. Only the last change makes the second issue qualify. What if neither qualifies? The check-in still belongs in the log.

The [December replay](checkin_coverage.md) checks real receipt times. The [summary script](checkins.py) keeps the first report per camp and UTC hour, even when it lacks a forecast. That avoids picking whichever report happens to match.

## 86. Which circles still need a pin?

A camp lead is a search circle. If a camp falls inside two circles, both disappear. How do we get them back when the camp moves?

Use meters on a small fictional map. Each circle has a center and a radius. The keys stay the same even when a circle is hidden.

```python
from math import dist

areas = {"A": ((0, 0), 600), "B": ((900, 0), 400), "C": ((2400, 0), 300)}

def remaining(camps):
    return [key for key, (center, radius) in areas.items()
            if not any(dist(center, point) <= radius for point in camps)]

listed = [(2400, 100)]
print(remaining(listed))
print(remaining(listed + [(600, 0)]))
print(remaining(listed + [(800, 0)]))
```

Expect A and B, then no circles, then A alone. The first private pin is exactly on the edge of A and inside B. Move it 200 m east and only B still contains it. C stays covered by the listed camp.

Try changing the boundary test to `<`. Which result changes? The [atlas](field_pins.js) uses straight-line distances over the globe for latitude and longitude. It repeats the check against all camps even when a search has hidden some of them. This tells us where a pin exists. [Visit photos](operations.md#private-pins-and-verification-photos) answer a different question.

## 87. Are we at the saved destination?

Two camps can share a wind forecast. Does setting either one as the current camp mean you reached the saved destination?

Try this example with fictional campsite records. Each tuple contains a camp identifier, a pin label and a weather cell. The labels stand in for the state and coordinates checked by the [planner](planner.js).

```python
start = ("A", "gate", 1)
target = ("B", "beach", 2)
other = ("C", "bay", 2)
revised = ("B", "new entrance", 2)

def at_destination(current):
    return current is not None and current[:2] == target[:2]

for camp in (None, start, target, other, revised):
    print(at_destination(camp))
```

Only the third line should be true. The slice `[:2]` takes the identifier and pin. Try using only the identifier, then only the weather cell. Which record would fool each test?

Now consider a traveler who selected the destination a day early. Knowing which camp is selected tells us whether to show the drive check. It cannot tell us when the van arrived. The [arrival view](operations.md#after-a-move) keeps the forecast checks tied to the original schedule and provides the current camp forecast separately.

## 88. What happens after 4 PM?

Imagine you reached the beach at noon. The next six hourly comfort scores run from noon through 5 PM. Before running the code, predict whether you can see two scores below 80 in a row if you stop reading at 4 PM.

```python
scores = [93, 86, 82, 80, 79.9, 73]

def first_pair(values):
    for i in range(len(values) - 1):
        if values[i] < 80 and values[i + 1] < 80:
            return 12 + i
    return None

print(first_pair(scores[:5]))
print(first_pair(scores))
```

The five daytime samples give `None`. With the 5 PM forecast included, the answer is `16`, or 4 PM. The first hour of the pair was already on screen. You needed one more hour to recognize it.

Try rounding the scores before the comparison. What happens to 79.9? Change the 3 PM score from 80 to 79 and run the original function again. Which hour starts the first pair now?

The [December replay](early_wind.md) checks 21 consecutive samples. In a real forecast, check the UTC timestamps before treating neighboring values as consecutive hours. A missing sample or repeated local hour can otherwise mislead you.

## 89. Why did the gain stay the same?

The night before a drive, you expect seven more comfortable hours if you move. At 10:30 AM the screen still says seven. Could the new forecast have made staying more attractive?

Use the same noon setup in each row. Each pair gives the comfortable hours for staying first and moving second. Before running the code, predict which change comes from the clock.

```python
def gain(stay, move):
    return move - stay

evening = gain(7, 14)
still_ahead = gain(6, 14)
morning = gain(7, 14)

time_passed = still_ahead - evening
wind_update = morning - still_ahead
print(time_passed, wind_update)
assert evening + time_passed + wind_update == morning
```

You should get `1 -1`. One hour you could have spent at the starting camp is past or underway. The gain goes up by one. The new forecast then gives staying another comfortable hour in the remaining window. The gain drops by one.

Try changing only the last pair to `gain(9, 14)`. How much of the change comes from wind? What would you miss by comparing only the first and last rows?

The [December drive example](morning.md) uses these same counts. It also checks which forecast files had actually arrived by each simulated decision time.

## 90. Was the file ready?

The last weather response arrived 30 seconds before a simulated departure. Is that enough information to say the computer finished the map?

Use the [December clocks](atlas_history.md) in UTC. The result timestamp tells us the latest time by which the builder had already replaced the HTML.

```python
from datetime import datetime

received = datetime.fromisoformat("2026-12-22T17:29:30+00:00")
reported = datetime.fromisoformat("2026-12-22T17:29:31.593+00:00")
cutoff = datetime.fromisoformat("2026-12-22T17:30:00+00:00")

assert reported >= received
print((cutoff - received).total_seconds())
print((cutoff - reported).total_seconds())
print(reported <= cutoff)
```

The download left 30 seconds. By the time the success report appeared, 28.407 seconds remained. We know the local file was ready by then if both clocks agree.

Change the report time to `17:30:00.001`. The last answer becomes false. We now lack proof that the file was ready by departure. The build itself could still have finished before the cutoff. What evidence would tell you when the traveler actually saw the update?

## 91. Which tab has newer wind?

An older atlas downloaded the midnight forecast at 15:30 UTC. A replacement file has the noon forecast. Both runs are under 24 hours old. Should you still be able to save the earlier preview?

Use UTC for every time. Assume both files have already passed the checks on their weather points and wind values. The two tabs can read the same local notice.

```python
from datetime import datetime, timedelta

def utc(time):
    return datetime.fromisoformat(f"2026-12-30T{time}+00:00")

def pause_preview(active_run, other_run, received, now):
    usable = received <= now < other_run + timedelta(hours=24)
    return usable and other_run > active_run

old = utc("00:00")
new = utc("12:00")
received = utc("19:03:58")
now = utc("19:04")
print(pause_preview(old, new, received, now))
print(pause_preview(new, new, received, now))
```

The old tab pauses. A second copy of the noon run leaves the comparison available. Try changing `now` to `19:03`. Why would using the noon forecast then give a simulated traveler an advantage they did not have?

The [file transfer check](shared_wind.md#opening-a-replacement-file) uses actual receipt times. The atlas can notice another file only after it opens. A receipt alone tells us nothing about when someone read the forecast.

## 92. Can one missing hour cost a station?

The first nine days produced 420 matches out of 432 station hours. Can you tell from that total which station could run out of training days?

Start in the project root. Read the [public counts](summary/fit_hours.csv) for La Paz. Each row represents one UTC hour across the 28 dates. Every hour needs at least 20 matches. For this exercise, assume that earlier gaps stay missing and every remaining date matches.

```python
import csv

with open("research/summary/fit_hours.csv", encoding="utf8") as stream:
    hours = [row for row in csv.DictReader(stream) if row["station"] == "LA_PAZ"]

def days_possible(row):
    return int(row["matched"]) + int(row["remaining"])

weakest = min(hours, key=days_possible)
print(weakest["hour_utc"], weakest["matched"])
print(days_possible(weakest) - 20)
print(days_possible(weakest) - 7 >= 20)
```

You should see `16 3`, then `2`, then `False`. At 16 UTC the station needs 17 more days. That leaves room for two more gaps. A missed Monday forecast takes seven dates out of consideration at every hour.

Change the station to `SANQUINTIN`. Which hour now has the fewest matches? Would losing one Monday leave room for another gap there? Check the [figure and pair comparison](fit_coverage.md) after trying it.

## 93. Does less unpaved road mean more pavement?

Try a made-up drive with a 90 km cutoff. Each tuple holds total kilometres, kilometres marked unpaved and kilometres with no surface listed. Pick the shortest option and then the one with the least marked unpaved road. Guess how the unknown distance changes before you run it.

```python
options = [(80, 9, 8), (84, 3, 15), (95, 1, 2)]
limit = 90
fits = [row for row in options if row[0] <= limit]

def surface_order(row):
    total, unpaved, unknown = row
    return unpaved, total, unknown

shortest = min(fits)
least = min(fits, key=surface_order)
for total, unpaved, unknown in (shortest, least):
    print(total, unpaved, unknown, unpaved + unknown)
```

Python compares tuples from left to right. The first `min` starts with total distance. The second uses the order returned by `surface_order`, so marked unpaved distance takes priority.

The 84 km option cuts marked unpaved distance by 6 km while adding 7 km of unknown surface. If all the unknown roads are unpaved, the combined distance goes from 17 to 18 km.

Raise the cutoff to 95. Which option wins now? How many kilometres could be unpaved if every unknown stretch is dirt? Compare this example with the [December beach results](surfaces.md).

## 94. Would the wrong week change the decision?

Imagine two forecasts. One predicts a gain of five calm hours and the other predicts twenty. If both recommend the same drive, swapping their dates changes the hourly predictions but leaves your travel plans alone.

Try this on the [station pairs](summary/week_match_pairs.csv). Start in the project root. Each pair has six forecast weeks, with a possible drive in each direction every week. Which pair made the same call six times?

```python
import csv

with open("research/summary/week_match_pairs.csv", encoding="utf8") as stream:
    pairs = [row for row in csv.DictReader(stream)
             if row["method"] == "raw" and row["omitted"] == "none"]

for row in pairs:
    forward = int(row["a_to_b"])
    back = int(row["b_to_a"])
    low = float(row["difference_low"])
    high = float(row["difference_high"])
    print(row["a"], row["b"], forward, back, round(low, 2), round(high, 2))
```

The La Paz and Todos Santos row shows `6 0 0.0 0.0`. Always making the same move leaves no room for the dates to matter. Look up `met` for this row. Did any of those six calls actually gain five equivalent hours?

Next change `"none"` to `"2026-12-14"` to remove the final week. For San Quintín and San Felipe, why do the two bounds now agree? Inspect `missing_reports` and check the [week comparison](week_match.md) after you try it.

## 95. How late can we set up?

A five-day move needs at least five extra comfortable daytime hours. Imagine that the earlier forecast gives you seven extra hours before travel. The current one gives you twelve. Both say the first comfortable hours at the destination start at 9 AM, 10 AM, 11 AM and noon.

Predict whether noon setup works in both forecasts, then try this.

```python
def hours_left(gain, comfortable_starts, setup):
    missed = sum(hour < setup for hour in comfortable_starts)
    return gain - missed

starts = [9, 10, 11, 12]
works = []
for hour in range(9, 18):
    previous = hours_left(7, starts, hour)
    current = hours_left(12, starts, hour)
    if min(previous, current) >= 5:
        works.append(hour)

print(works)
print(max(works))
```

The last shared setup time is 11 AM. Being ready at 11 keeps the hour starting at 11. Noon gives the earlier forecast only four extra hours.

Now remove 10 from `starts`. Imagine one fewer comfortable hour at **both** camps, so the gains of seven and twelve before travel stay the same. Does the shared deadline change? Compare your reasoning with the [December travel check](agreement.md).

## 96. Which column is Saturday?

On Wednesday, open a private camp forecast and select Saturday at 3 PM. Leave the atlas open until Thursday. If the first card is today and has index zero, which card should the atlas select now?

This example uses the winter offset at Tijuana for these dates. The atlas uses the camp’s time zone so it can also handle a change of offset.

```python
from datetime import datetime, timedelta, timezone

winter = timezone(timedelta(hours=-8))
selected = datetime(2027, 1, 2, 23, tzinfo=timezone.utc)
target = selected.astimezone(winter)
print(target.strftime("%a %b %d, %H:%M"))

def column(now):
    today = now.astimezone(winter).date()
    return (target.date() - today).days

before = datetime(2026, 12, 31, 7, 59, tzinfo=timezone.utc)
after = before + timedelta(minutes=1)
print(column(before), column(after))
```

The index changes from 3 to 2. The two checks have the same UTC date, but local midnight falls between them. Try subtracting the UTC dates instead. Why would keeping index 3 send you to Sunday?

A second problem appears when you inspect today. Each time an hour passes, the atlas drops that column. It looks for the selected hour by its UTC timestamp. If that hour has passed in a current forecast, the selection moves to the first remaining hour. [Try it with a private pin](operations.md#private-pins-and-verification-photos).

## 97. Can two forecasts suggest the same number of moves and disagree?

On Monday the raw forecast proposed 14 moves. On Tuesday it proposed 14 again. The **Confirm** rule counts only starts where both forecasts supported the same move. Which number do you need from that rule to tell how often the decision changed?

From the repository root, try this on the [published table](summary/drive_update.csv).

```python
import csv

with open("research/summary/drive_update.csv", encoding="utf8") as stream:
    totals = {
        row["method"]: row
        for row in csv.DictReader(stream)
        if row["issue"] == row["sector"] == row["donors"] == "all"
    }

row = totals["raw"]
shared = int(row["confirm_calls"])
canceled = int(row["keep_calls"]) - shared
added = int(row["replan_calls"]) - shared
unchanged = int(row["starts"]) - canceled - added
print(canceled, added, unchanged)
print(row["change_low"], row["change_high"])
```

Thirteen moves overlapped. The update canceled one, added one and left 38 choices unchanged. The second line gives the possible change in equivalent hours **per start**, allowing for missing readings. Both ends are negative.

Now try `"local_offset"` and `"speed"` in place of `"raw"`. Compare `monday_brier` with `tuesday_brier` as numbers. Lower is better. Which model improved its hourly error but gave up a large advantage on a drive? Check the [two forecast dates](drive_update.md) after making your prediction.

## 98. Are there two whole hours left?

It’s 2:20 PM at camp. The 2 PM score is 91 and the 3 PM score is 80. The 4 PM score is 79.9. You want two full forecast hours for an outing before 5 PM. Does a pair of green cells mean you have time?

```python
scores = {14: 91, 15: 80, 16: 79.9}
current_hour = 14

def starts(scores, first):
    choices = []
    for h in range(first, 16):
        if scores[h] >= 80 and scores[h + 1] >= 80:
            choices.append(h)
    return choices

shown = starts(scores, current_hour)
remaining = starts(scores, current_hour + 1)
print(shown, remaining)
```

The grid contains a pair starting at 14, but that hour has already begun. The second list is empty. The 4 PM score stays below 80 even though rounding to a whole number would produce 80. Change 79.9 to 80 and try again. The 3 PM start should now work. Why does the loop stop before 16?

The [current camp display](operations.md#wind-at-the-current-camp) keeps the hour underway visible and counts full hours separately. The overnight gust uses forecast timestamps. The next exercise explains why we dropped the assumed three-hour interval.

## 99. Can a peak stand alone?

Suppose a weather app says that each hourly value is the highest gust in the previous three hours. At 1 AM the interval starts at 10 PM. At 3 AM it starts at midnight. Together those intervals cover the entire 11 PM–2 AM interval. Could the middle value be higher than both neighbors?

![Overlapping three-hour intervals with invented speeds](summary/gust_clock.svg)

```python
gusts = [18, 26, 22]  # mph at 1 AM, 2 AM and 3 AM
before, middle, after = gusts
gap = middle - max(before, after)
print(gap, gap > 0)
```

The result is `4 True`. We found a contradiction. Change 22 to 26. Now the example is compatible with three-hour maxima. Could a series of one-hour maxima also give those same three numbers?

Try the [public table](summary/gust_timing.csv) from the repository root. The table includes a total and nine missing issues. Skip those rows when calculating the fraction from individual runs.

```python
import csv

with open("research/summary/gust_timing.csv", encoding="utf8") as file:
    runs = [r for r in csv.DictReader(file)
            if r["init_utc"] != "all" and r["available"] == "1"]
peaks = sum(int(r["night_peaks"]) for r in runs)
nights = sum(int(r["nights"]) for r in runs)
print(len(runs), peaks, nights, round(100 * peaks / nights, 1))
```

The 16 available runs give 169 of 816, or 20.7%. Replace `night_peaks` with `night_margin` to count peaks at least 1 mph above both neighbors. Why would even one example matter for a claim about **every** hour? See the [timing check](gust_timing.md) for what this tells us about the chart.

## 100. How can a curve change a comfort score?

Imagine the forecast gives gusts of 18 mph at both 10 AM and 4 PM. A straight line stays at 18 mph. A smooth curve also uses the earlier and later values, both 10 mph here. Would 1 PM count as a comfortable hour if the wind were 8.3 mph?

![Example showing a 1 PM score of 79.5 on a smooth curve and 80.5 on a straight line](summary/steps.svg)

Try this from the repository root. The formula for `smooth` is the midpoint of a cubic Hermite curve with centered slopes. The term divided by 16 adjusts the midpoint using the two outer values.

```python
a, b, c, d = 10, 18, 18, 10  # 4 AM, 10 AM, 4 PM, 10 PM
wind = 8.3
line = (b + c) / 2
smooth = line + (b + c - a - d) / 16

def score(gust):
    wind_loss = min(75, 5 * max(0, wind - 5))
    gust_loss = min(25, max(0, gust - 15))
    return 100 - wind_loss - gust_loss

for gust in [line, smooth]:
    print(gust, round(score(gust), 1), score(gust) >= 80)
```

The estimates differ by 1 mph. The score changes from 80.5 to 79.5. Try `wind = 8`. Does the same difference still change which hours count?

Now check whether a lost hour necessarily changes a drive. The public table holds both methods, two lengths of stay and a row for each available forecast. Read only the five-day totals.

```python
import csv

with open("research/summary/step_choices.csv", encoding="utf8") as file:
    for row in csv.DictReader(file):
        if row["init"] == "all" and row["days"] == "5":
            changed = sum(int(row[k]) for k in ["added", "dropped", "switched"])
            print(row["method"], row["stretch"], changed)
```

Changing gusts alone affected 15 daily stretches and zero drives. Including the wind vector affected 91 stretches and three decisions. The [replay](steps.md) explains why those two counts use different denominators.

## 101. Can a better percentage leave fewer options?

You plan two hours outside. One rule picks a start from the latest forecast. Another requires the previous forecast to support both hours too. Which rule gives you more starts that still look good when the next forecast arrives?

![Two bars compare outcomes for the same 819 forecast opportunities](summary/hour_agreement.svg)

Try this from the repository root. A pass means both hours still score at least 80 in the next forecast.

```python
import csv

with open("research/summary/hour_agreement_choices.csv", encoding="utf8") as file:
    row = next(r for r in csv.DictReader(file)
               if r["current_utc"] == "all" and r["day"] == "all")

offered = int(row["paired"]) - int(row["paired_none"])
shared = offered - int(row["paired_drop"])
for rule, count in [("single_pass", offered), ("shared_pass", shared)]:
    passed = int(row[rule])
    print(rule, passed, count, round(100 * passed / count, 1))
```

The percentage rises from 91.2 to 95.1, yet the number passing falls from 747 to 725. The second rule drops 57 options. Thirty of them would still have passed. Shifting the start gains eight, leaving 22 fewer passing starts overall.

Change the second `"all"` to `"1"` for tomorrow or `"5"` for day five. Which day benefits from waiting for agreement? Check the [study](hour_agreement.md) before deciding whether that difference will repeat. These are forecasts of the same weather at overlapping locations and dates.

## 102. How many first picks are within reach?

Your top card is 900 km away. Could one of the other two be nearby? Look for searches where the first card is beyond 100 km but at least one card is inside the radius. Run this from the repository root.

```python
import csv

with open("research/summary/pick_distance.csv", encoding="utf8") as file:
    rows = list(csv.DictReader(file))

scope = "all"
row = next(r for r in rows if r["issue"] == "all" and r["scope"] == scope)
first_near = int(row["starts"]) - int(row["far"])
other_near = int(row["far"]) - int(row["all_far"])
none_near = int(row["all_far"])
print(first_near, other_near, none_near)
assert first_near + other_near + none_near == int(row["starts"])
```

With all fees, the first pick was nearby 76 times. Another 94 searches had a nearby second or third card. In 342 searches all three were farther away. Those 342 searches still had a local camp to show once the radius was applied. The current camp itself could win.

Change `scope` to `"beach"`. Compare `none_near` with `int(row["empty"])`. How many times did the radius reveal a free beach that had missed the top three? The [comparison](pick_distance.md) explains why a new first card can still leave you better off staying.

## 103. What if we have to start at noon?

Suppose you need two hours outside at noon every day. One rule chooses a camp for any two calm hours. Another chooses for noon. To compare them fairly, count successful **noon** outings for both choices. Run this from the repository root.

```python
import csv

with open("research/summary/outing.csv", encoding="utf8") as file:
    rows = list(csv.DictReader(file))

method = "raw"
for row in rows:
    if row["issue"] != "all" or row["sector"] != "all":
        continue
    if row["method"] == method and row["start"] == "12":
        gain = int(row["change_low"])
        assert gain == int(row["change_high"])
        print(row["period"], row["starts"], gain, gain / int(row["starts"]))
```

The raw forecast gains 2 outings across 16 decisions in the main period and loses 8 across 24 earlier ones. Dividing by all decisions gives the average change for a camper facing the choice, including days when both rules picked the same place.

Try `"direction"`, `"geography"` and `"local_rate"`. Which method had the largest noon gain in both periods? The [study](outing.md) explains how a choice that never changes with the weather can win. The assertion works at noon because all those reports were present. At other starts, print both bounds before drawing a conclusion.

## 104. What did it cost to catch one good move?

A camper is already at the station with more calm noon outings in October. A Monday forecast suggests moving for at least one extra outing over the next five days. Did it catch the weeks when leaving helped? How often did a proposed move pay off?

Run this from the repository root. Each row here summarizes the same 20 choices using a different method. The grouped data are public.

```python
import csv

with open("research/summary/reversals.csv", encoding="utf8") as file:
    rows = list(csv.DictReader(file))

rule = "count"
for row in rows:
    if (row["period"], row["sector"], row["rule"]) != ("five", "all", rule):
        continue
    if row["method"] not in {"stay", "raw", "direction", "geography", "clock"}:
        continue
    opportunities = int(row["better"])
    moves = int(row["moves"])
    wins = int(row["move_better"])
    caught = f"{wins}/{opportunities}" if opportunities else "no opportunities"
    paid_off = f"{wins}/{moves}" if moves else "no moves"
    assert row["low"] == row["high"]
    print(row["method"], caught, paid_off, int(row["low"]))
```

Raw IFS caught **1 of 1** opportunities, yet only **1 of 15** proposed moves paid off. The last number is −19 days outside across all choices. The first fraction is recall. The second is precision. With zero proposed moves the second fraction is undefined.

Change `rule` to `"sum"` to add daily scores before comparing stations. Did the model using speed and time (`clock`) cut losses by finding the right move or by making fewer moves? The [chart and study](reversals.md) show why a single useful move tells us so little about the next week. The assertion checks for exact totals on the first five weeks. For the December 14 receipt, print both bounds instead.

## 105. How often do extra hours change the plan?

A five-day alternative offers 17 more comfortable hours after a noon setup. The planner says to stay. Can those results agree? Check the first reason behind each stay. Run this from the repository root using the grouped [results](summary/stay_reasons.csv).

```python
import csv

with open("research/summary/stay_reasons.csv", encoding="utf8") as file:
    rows = list(csv.DictReader(file))

radius = "100"
selected = [row for row in rows if row["radius"] == radius]
stays = sum(int(row["stays"]) for row in selected)
extra = sum(int(row["five_after_noon"]) for row in selected)
print(extra, "of", stays, f"({extra / stays:.1%})")

for row in selected:
    if int(row["five_after_noon"]):
        print(row["reason"], row["five_after_noon"])
```

There were 83 such cases in 403 stays, or 20.6%. The first reason in 33 of those 83 was `daytime`. The average Daytime gain was too small for the distance. In six it was `consistency`. Too few individual days improved by ten points.

Try 200 km. Each stay appears under its first failed check, and a drive can fail several. At this larger radius, five leading alternatives failed the consistency check first but relaxing that requirement added only four moves. Use the [drive table](summary/stay_drives.csv) and [study](stay.md) to check how many distinct routes those four covered. Why would counting four independent examples overstate the evidence?

## 106. When can extra hours hide a poor drive?

On departure morning, you still expect eight extra comfortable hours by moving. Does that mean the Daytime gain covers the distance? Count how many saved moves we could check and how many gave conflicting answers. Run this from the project root with the [morning results](summary/daybreak.csv).

```python
import csv

with open("research/summary/daybreak.csv", encoding="utf8") as file:
    for row in csv.DictReader(file):
        if row["receipt"] != "all":
            continue
        moves = int(row["moves"])
        eligible = int(row["eligible"])
        hours = int(row["hours"])
        both = int(row["both"])
        conflict = hours - both
        assert conflict == int(row["conflict"])
        print(row["radius"], "km", eligible, "of", moves, "checked")
        print(conflict, "of", eligible, "checks disagreed")
        print("Distinct weather examples with a conflict", row["conflict_windows"])
```

At 100 km we could check 10 of 29 moves. Ten offered enough extra hours, but only nine passed both tests. Why would dividing one conflict by 29 be misleading? Print `row["expired"]` and `row["outside"]` inside the loop to account for the other mornings.

At 200 km, two of 17 checks disagreed. The [replay](daybreak.md) shows why both came from the same weather example as the one at 100 km. Try counting how many updates arrived too late to check the whole night but still arrived in time to check the day.

## 107. When was the forecast actually available?

Imagine opening a saved plan at 8 AM and finding an expired forecast. You later find a file for that morning in the archive. Could you have used it before the first daytime hour? Run this from the project root with the [late forecast table](summary/reconnect.csv).

```python
import csv

radius = "100"
with open("research/summary/reconnect.csv", encoding="utf8") as file:
    rows = {r["source"]: r for r in csv.DictReader(file) if r["radius"] == radius}

total = rows["all"]
same_day = int(rows["original"]["expired"])
by_nine = int(total["received_by_nine"])
later = int(rows["recovered"]["expired"])
missing = int(rows["missing"]["expired"])
assert same_day + later + missing == int(total["expired"])
print("By nine", by_nine)
print("After nine that day", same_day - by_nine)
print("Recovered for research", later)
print("Distinct comparisons by nine", total["received_windows"])
```

The counts are 2, 7 and 6. The two timely checks share one weather comparison. For the other 13 checks the computer had no new file by the cutoff. Receiving a forecast on a computer also leaves open when someone actually saw it on a phone.

Try 200 km. Why do the 23 expired checks yield only 22 ordinary hours comparisons? Print `total["warning"]` and read the [December 29 example](reconnect.md). Count the warning separately before deciding how many comparisons cleared both thresholds.

## 108. Can a recent station miss the morning?

La Paz reported 65 of 80 study hours. Would you count on having enough data to learn its usual wind at 16 UTC? Open the [ten-day calendar](summary/fit_lapaz.svg) and count **down** that hour's column. The benchmark needs 20 days at each hour over four weeks.

```python
import csv

hour = "h16"
with open("research/summary/fit_lapaz.csv", encoding="utf8") as file:
    days = list(csv.DictReader(file))

matched = sum(day[hour] == "matched" for day in days)
gaps = sum(day[hour] == "gap" for day in days)
assert matched + gaps == len(days)
remaining = 28 - len(days)
needed = 20 - matched
margin = remaining - needed
print("Days matched", matched)
print("Days still needed", needed, "of", remaining)
print("Extra misses we can absorb", margin)
```

The comparison inside `sum` gives one for a match and zero otherwise. At 16 UTC we have 3 matches and need 17 of the 18 dates left. We can miss one more if earlier gaps persist and earlier matches hold.

Try `"h20"`. The margin rises to eight days. Extra reports at 20 UTC cannot fill the 16 UTC column. Now compare `breaks` and `gaps` on December 27. One long break between consecutive timestamps on the same UTC date covered four study hours. [See how that affects the station comparisons](fit_gaps.md#how-much-room-remains).

## 109. What can a map search recover?

Suppose you zoom in on the coast and none of the three numbered wind picks are on your screen. Are there other free beaches here, or are there no matching camps at all? Use the [map search counts](summary/map_area.csv) from one five-day forecast to separate those cases.

```python
import csv

with open("research/summary/map_area.csv", encoding="utf8") as file:
    rows = list(csv.DictReader(file))

zoom = "8"
for row in rows:
    if row["fee"] != "beach" or row["zoom"] != zoom:
        continue
    outside = int(row["broad_none"])
    empty = int(row["no_point"])
    recoverable = outside - empty
    assert recoverable == int(row["outside_with_option"])
    print(row["width"], "px", recoverable, "of", outside, "views had a local option")
```

At 8× the phone has 17 such views and the desktop has 18. Why can you subtract all empty views? Every numbered camp qualifies for the same fee filter. If the view has no qualifying point, all three numbered camps must be outside it.

Try 4×. The wider view brings more camps into consideration. These are repeated searches over the same weather. [Compare the two screens](map_area.md) before treating a change in first choice as a change in the wind.

## 110. Do the same hours stand out?

For a pair of camps sharing a wind forecast, the [shoreline study](peer.md) checks how much water lies upwind of each pin. It calls a difference strong when at least three quarters of the samples at one pin and at most one quarter at the other are over ocean.

Can the first kilometer and the full ten kilometers flag the same hour? Use the public counts to split the [pair-hours](summary/peer_water.csv) into four groups.

```python
import csv

with open("research/summary/peer_water.csv", encoding="utf8") as file:
    rows = {r["group"]: r for r in csv.DictReader(file)}

row = rows["daytime"]
used = int(row["used"])
overlap = int(row["first_and_both"])
short_only = int(row["first"]) - overlap
long_only = int(row["both"]) - overlap
neither_range = used - short_only - long_only - overlap
print(short_only, long_only, overlap, neither_range)
```

You should see 27, 15, 0 and 78. The column `both` means **both maps agree at 10 km**. The column `first_and_both` counts hours that also qualify at 1 km. In this forecast the two distances flagged entirely different hours. The first kilometer uses just one map.

Replace `"daytime"` with `"between"` to study the 46 interpolated hours. Then try `"model_step"`. The two rows divide up the original 120 hours. A change in counts between those rows alone cannot establish an effect of interpolation. The hours come from different parts of the forecast.

## 111. Can a strong average hide a windy day?

Suppose you only open a camp when its five-day score displays at least 80. How often would you still see a date with no daytime hour reaching 80? In the [search replay](low_days.md) the denominator you want is `display80`. It excludes searches without a pick and those with lower scores.

```python
import csv

scope = "beach"
with open("research/summary/low_days.csv", encoding="utf8") as file:
    row = next(r for r in csv.DictReader(file) if r["scope"] == scope)

shown = int(row["display80"])
flagged = int(row["display80_flag"])
rounded_up = flagged - int(row["raw80_flag"])
print(f"{flagged} of {shown} ({flagged / shown:.1%})")
print(f"{rounded_up} flagged picks reached 80 by rounding")
```

Expect 57 of 186 (30.6%). Rounding accounts for six of those picks. Change `scope` to `"all"` and check whether the fraction grows or shrinks. You should find 75 of 281 (26.7%). Why can the count increase as the fraction drops?

Then open the [follow-up table](summary/low_days_follow.csv). For `beach`, divide `next_flag` by `timely` for the `near` and `below75` rows. The first gives 8 / 14, the second 117 / 125. Here we count a forecast point and target daytime just once per original issue. These fractions tell you how often a flag persisted in the next forecast. To check actual wind you would need observations.

## 112. Where did the improvement come from?

The [station study](day_flag.md) compared a raw wind forecast with one adjusted using each station's October readings. Each missed windy day or false flag counts as one error. The adjusted rule made four fewer errors overall. Was the gain spread evenly across Baja?

In the [local results](summary/day_flag_local.csv), `only` keeps a station by itself and `without` removes it. The forecasts stay fixed. You can check the subtraction two ways.

```python
import csv

with open("research/summary/day_flag_local.csv", encoding="utf8") as file:
    rows = {(r["sample"], r["station"]): r for r in csv.DictReader(file)}

def avoided(row):
    return int(row["raw_errors"]) - int(row["adjusted_errors"])

station = "CABOPULMO"
total = avoided(rows["all", "all"])
here = avoided(rows["only", station])
elsewhere = avoided(rows["without", station])
assert total == here + elsewhere
print(total, here, elsewhere)
```

Expect `4 3 1`. Now use `"PLAYASROSARITO"`. You should see `4 -1 5`. The negative value means the correction added an error there. Removing the station makes the pooled improvement look bigger.

For a second check, compare `speed` and `raw` in the [model table](summary/day_flag_methods.csv) with `issue`, `sector` and `donors` all set to `all`. Which has the lower Brier score? Which catches more of the 30 events? The first question uses the entire probability forecast. The second depends on whether each probability reaches the flag threshold.

## 113. Which check-ins count after a pin moves?

Suppose you check in twice at one spot, then move a short way down the beach. All three reports fall in one UTC hour. The second spot could even share a forecast with the first. How many reports should enter the hourly summary?

Try the [offline summary](checkins.py) with invented examples. The letters stand in for the location keys generated by the atlas. Run from the project root.

```python
import sys
sys.path.insert(0, "research")
from test_checkins import sample, export
from checkins import first_reports

def check_in(number, minute, spot):
    row = sample(number, minute)
    row["camp"].update(precision="pin", id="spot-" + spot * 64)
    return row

early = check_in(1, 5, "a")
early.update(match="missing", wind=None)
repeat = check_in(2, 20, "a")
moved = check_in(3, 35, "b")

files = [export(early, repeat), export(repeat, moved)]
total, rows = first_reports(files)
matches = sum(row["wind"] is not None for row in rows)
print(total, len(rows), matches)
```

Expect `3 2 1`. The duplicate export adds no report. The first spot contributes its earliest impression, even though it lacked a forecast. The second spot contributes a forecast match. Replace `"b"` with `"a"` in the last check-in. Why does the answer become `3 1 0`?

Choosing the later report just because it has a forecast would hide the gap at the first check-in. Keeping different spots separate also matters when both have the same name. Reports from the same traveler, weather system or forecast point can still be correlated.

## 114. Does the whole meter reading fit in the hour?

A check-in saved at 11:30 AM local time has an earlier forecast for 11 AM. At 11:08 you copied a ten-minute average from a handheld meter. Does that average fit entirely within the forecast hour?

This [public example](test_checkins.py) uses UTC, eight hours ahead of the camp in this example. Try two end times. Neither reading is real.

```python
import sys
sys.path.insert(0, "research")
from test_checkins import reading
from checkins import validate, meter_mph, meter_timing

for minute in (8, 10):
    row = reading(observed=f"2026-12-20T19:{minute:02d}:00Z",
                  speed=4.1, unit="m/s", seconds=600)
    validate(row)
    mph = meter_mph(row["meter"])
    print(minute, round(mph, 1), meter_timing(row))
```

Both readings convert to 9.2 mph. At minute 8 the interval started two minutes before 11, so you get `cross_hour`. At minute 10 it began exactly at 11 and you get `within_hour`. Try `seconds=300` to see what changes.

Clock alignment tells us which readings fit. It cannot resolve different heights, shelter, instrument response or sampling periods. Keep the original units and the meter's own time interval with each reading.

## 115. Does a later arrival cost a whole outing?

Suppose the next five days each have four comfortable hours at your pin and five at a listed camp. A camper wants two consecutive hours outside. If the van is set up at 2 PM tomorrow, will the drive leave more time for that outing?

Run this invented example with Python 3. The input sets contain the local start hours of daytime forecasts scoring at least 80.

```python
def available(days, setup):
    hours = 0
    outings = 0
    for i, slots in enumerate(days):
        start = setup if i == 0 else 9
        usable = {h for h in slots if h >= start}
        hours += len(usable)
        if any(h + 1 in usable for h in usable):
            outings += 1
    return hours, outings

here = [{9, 10, 11, 12} for _ in range(5)]
there = [{10, 11, 12, 13, 14} for _ in range(5)]
print("Stay", available(here, 9))
for setup in (9, 12, 14, 17):
    print("Ready by", setup, available(there, setup))
```

Staying gives **20 hours across five days with an outing**. At 2 PM the other camp has only one comfortable hour left on day one. You get **21 hours but only four days with an outing**. Try 1 PM. The 1 PM and 2 PM slots now touch, restoring that first outing.

The [pin comparison](operations.md#comparing-five-days-from-a-private-pin) uses the same rule. A range of arrival times describes the cost of setup. It tells you nothing about the size of the forecast error.

## 116. How many early gains survive setup?

From the project root, use the [public counts](summary/outing_road.csv) to ask how many comparisons still favor the drive on comfortable hours at noon. The same forecasts appear under two road assumptions. Pick just one pin radius and use its total row.

```python
import csv
from pathlib import Path

with Path("research/summary/outing_road.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def gains(r):
    early = int(r["comparisons"]) - int(r["none"])
    noon = early - int(r["gone_noon"])
    return early, noon, int(r["still_17"])

total = next(r for r in rows if r["radius"] == "1" and r["group"] == "all")
early, noon, late = gains(total)
print(early, noon, late)
print(f"{noon / early:.1%} of early gains remained at noon")
```

The result is **712 of 931**, or **76.5%**. Dividing by 1,980 instead includes 1,049 cases that never had a gain. Try changing `"all"` to `"neither"` to see how many gains persist even where both map tests exceed the example road budget.

The [study](outing_road.md) counts opportunities to compare two forecasts. A larger count can reflect repeated weather at the same pair of camps.

## 117. Which 1 AM is in the saved forecast?

A northern Baja camp has two forecast samples labeled 1 AM when the clock goes back. They have different UTC offsets. The atlas matches the UTC timestamp before opening the chart. The same rule matters for comparing forecasts against instrument readings.

These sample strings use the offsets on the atlas's northern clock for November 1, 2026. They already contain all the time-zone information Python needs for these two moments. You can run the example offline.

```python
from datetime import datetime, timezone

run = datetime.fromisoformat("2026-10-31T12:00:00+00:00")
local = ["2026-11-01T01:00:00-07:00", "2026-11-01T01:00:00-08:00"]
leads = []
for label in local:
    utc = datetime.fromisoformat(label).astimezone(timezone.utc)
    lead = int((utc - run).total_seconds() / 3600)
    leads.append(lead)
    print(utc.isoformat(), lead)
```

The first 1 AM is 08 UTC, 20 hours into the run. The second is 09 UTC, 21 hours into the run. If you matched by date and hour alone, you could attach the first forecast to the second observation. For other dates, keep the offset from each source or use the relevant time-zone database.

Try changing just the second offset to `-07:00`. Both timestamps now identify the same hour. [Using saved wind at camp](operations.md#saved-wind-at-your-current-camp)

## 118. Can I resume the download?

Suppose the browser saved the first group of points and lost the connection on the second. The atlas requests 00 and 12 UTC runs after a six-hour allowance. Which run would it request when the connection returns?

```python
from datetime import datetime, timedelta

def target(when):
    cutoff = when - timedelta(hours=6)
    return cutoff.replace(hour=12 if cutoff.hour >= 12 else 0,
                          minute=0, second=0, microsecond=0)

failed = datetime.fromisoformat("2026-12-31T18:13:48+00:00")
retries = [datetime.fromisoformat("2027-01-01T05:59:00+00:00"),
           datetime.fromisoformat("2027-01-01T06:00:00+00:00")]
same_run = [target(t) == target(failed) for t in retries]
for t, same in zip(retries, same_run):
    print(t.isoformat(), target(t).isoformat(), same)
```

At 05:59 UTC the browser can recheck the saved group for the December 31 noon run. At 06:00 UTC the January 1 midnight run becomes eligible and needs a fresh set. The one-minute difference crosses a model boundary. Try moving the second retry one second earlier.

The clock gives only the first check. The points, units, timestamps, values and saved group digest must also pass. A failed attempt has no complete forecast receipt and cannot establish when the provider had every hour ready. [Read the retry panel](operations.md#when-did-the-last-update-fail).

## 119. Where did the moves drop out?

Suppose you want to leave tomorrow for a beach, and you can consider a paid camp. How often did an earlier forecast, a road test or a late setup change the picture? Start with the [grouped counts](summary/drive_maps.csv) and run this from the repository root.

```python
import csv
from pathlib import Path

path = Path("research/summary/drive_maps.csv")
with path.open(encoding="utf8", newline="") as f:
    rows = list(csv.DictReader(f))

cases = {r["category"]: int(r["cases"]) for r in rows
         if r["scope"] == "beach_all" and r["first_day"] == "1"
         and r["radius"] in ("all", "1")}
checks = ["moves", "agreed", "below", "below_at_15"]
left = [cases[k] for k in checks]
dropped = [before - after for before, after in zip(left, left[1:])]
print(left, dropped)
assert sum(dropped) + left[-1] == left[0]
```

The counts narrow from 24 to 15 to 14 to 13. The successive losses are 9, 1 and 1. Each move drops out once, at its first missed check. The last 13 count proposals, including repeated drives. Look at the `drives` column of `below_at_15` for the same search and radius. Just four distinct drives remain.

Try changing `"beach_all"` to `"free"`. These searches overlap, so keep the results separate. The `"all"` records describe both radius settings. The numbered rows cover the same drives with different assumptions about how close a road point must be to the camp. [Read the comparison](drive_maps.md).

## 120. How close are two compass directions?

The forecast says 359° and the station says 1°. Sketch north on a circle. How many degrees separate the two? Then predict what happens to the compass label when the wind goes from 11° to 12°.

Run this from the repository root with the [public station counts](summary/direction.csv).

```python
import csv
from pathlib import Path

def gap(a, b):
    clockwise = (b - a) % 360
    return min(clockwise, 360 - clockwise)

def sector(angle):
    return int((angle + 11.25) % 360 // 22.5)

for a, b in [(359, 1), (11, 12)]:
    print(gap(a, b), sector(a), sector(b))

path = Path("research/summary/direction.csv")
with path.open(encoding="utf8", newline="") as f:
    rows = [r for r in csv.DictReader(f)
            if r["group"] == "station" and r["method"] == "raw"]

closest = min(rows, key=lambda r: float(r["mae"]))
largest = max(rows, key=lambda r: int(r["water"]) / int(r["n"]))
print(closest["name"], largest["name"])
print(f'{int(largest["water"]) / int(largest["n"]):.1%}')
```

`%` wraps the angle around north. Adding half a sector puts north at the center of sector zero. The first pair is 2° apart in one sector. The second is 1° apart in two sectors.

San Felipe appears twice. It had the lowest mean angle error and the largest fraction of hours with a big change in mapped ocean share, 34.0%. The denominator matters because each station contributed a different number of hours. What changes when you replace `"raw"` with `"rotate"`? Check the [station comparison](direction.md) and explain why a lower average error might still be a poor reason to adjust a forecast at camp.

## 121. Was the update in time?

The build finished at 10:29:31.593 AM. You open the atlas at 10:30 AM. Predict what happens if the file takes another five seconds to reach the device, then try 30 seconds.

Run this from the repository root. Both times below are local to the same place on the same morning.

```python
import csv
from datetime import datetime, timedelta
from pathlib import Path

ready = datetime.fromisoformat("2026-12-22T10:29:31.593")
opening = datetime.fromisoformat("2026-12-22T10:30:00")
margin = opening - ready
print(margin.total_seconds())

with Path("research/summary/build_waits.csv").open(encoding="utf8") as f:
    rows = [r for r in csv.DictReader(f)
            if r["at"] == "10:30" and r["scope"] == "free"]

for r in rows:
    delay = timedelta(milliseconds=int(r["extra_ms"]))
    print(delay.total_seconds(), delay <= margin, int(r["checked"]))
```

The margin was 28.407 seconds. At exactly that delay the update still qualifies. One millisecond later, the number of available comparisons falls from nine to five. Read the `hidden_down` column. Why can four checks disappear at once? They depended on a single forecast. Try changing `"free"` to `"all"` and compare the two searches separately. [Read the replay](build_waits.md).

## 122. Which station did the model miss?

The model averaging three compass directions predicted a wind difference of at least 2 mph in 60 hours. It got the size category and the windier station right 30 times. Does it work equally well in both directions?

Run this from the repository root with the [grouped counts](summary/pair_sides.csv).

```python
import csv
from pathlib import Path

with Path("research/summary/pair_sides.csv").open(encoding="utf8") as f:
    rows = [r for r in csv.DictReader(f) if r["method"] == "three"]

for row in rows:
    actual = int(row["large"])
    predicted = int(row["called"])
    hits = int(row["hit"])
    precision = f"{hits / predicted:.0%}" if predicted else "no calls"
    recall = f"{hits / actual:.0%}" if actual else "no observations"
    print(row["higher"], precision, recall)
```

Precision asks how often a call was right. Recall asks how many actual cases it caught. For stronger airport winds both answers are 50%. For stronger SMN winds the model made zero calls, so precision is undefined. It caught zero of 19 actual cases, giving 0% recall.

Try `"wind"` and `"hour"`. Then check [mean absolute errors](summary/pair_wind.csv) in the `all` rows. Why might a model with the smallest average miss still be a poor choice for detecting a large difference between two locations? [Read the interpretation](pair_wind.md).

## 123. Would moving gain five hours?

The [airport comparison](airport_turns.md) counted hours with reported wind at or below 9 mph. A move adds one if only the destination meets that test and costs one if only home does. A tie adds zero. What can you conclude if you see a gain of ten but eleven hours are missing?

Run this from the repository root. It uses the [public decision table](summary/airport_moves.csv). Pick one method so you count each pair and week once.

```python
import csv
from pathlib import Path

with Path("research/summary/airport_moves.csv").open(encoding="utf8") as f:
    rows = [r for r in csv.DictReader(f)
            if r["method"] == "raw" and r["a"] == "MMLP"
            and r["b"] == "MMSL" and r["issue"] == "2026-11-23"]

for row in sorted(rows, key=lambda r: int(r["minutes"])):
    missing = 40 - int(row["matched"])
    seen = int(row["gain_seen"])
    low, high = seen - missing, seen + missing
    if low >= 5:
        result = "supported"
    elif high < 5:
        result = "below"
    else:
        result = "unresolved"
    print(row["minutes"], low, high, result)
```

At five minutes the gain could be anywhere from **−1 to +21**. At ten minutes it narrows to **+11 to +13**. The weather forecast stayed the same. You allowed observations farther apart in time to stand in for simultaneous readings. What might that change on a gusty day?

Try `"offset"` and print `row["predicted_gain"]` too. Which numbers depend on the forecast? Which depend on the reports? Check your bounds against `low` and `high` in the table. In the atlas, [Totals](operations.md#which-hours-change) uses the same idea of adding and losing hours with a fuller comfort score and time for setup.

## 124. What does one minute cost?

If you tap at 11:45, a report stamped 11:40 is within five printed minutes. At 11:46 that report drops out. Some new reports enter the window too. How do these two effects combine?

Run this from the repository root with the [grouped timing counts](summary/meter_taps.csv). Each row covers one airport, one week and one shift from the planned minute. Keep the November check weeks separate from October, when the minute was chosen.

```python
import csv
from pathlib import Path

with Path("research/summary/meter_taps.csv").open(encoding="utf8") as f:
    rows = [r for r in csv.DictReader(f) if r["phase"] == "check"]

def total(column, shift):
    return sum(int(r[column]) for r in rows if int(r["shift"]) == shift)

baseline = total("matched", 0)
for shift in (-2, -1, 0, 1, 2):
    lost = total("lost", shift)
    new = total("new", shift)
    matches = baseline - lost + new
    assert matches == total("matched", shift)
    print(45 + shift, lost, new, matches)
```

One minute later, 237 opportunities disappeared and 11 appeared. The net change was 226 fewer, leaving **429 of 720**. One minute earlier, only 11 disappeared. Why is the change so uneven? Check the number of reports exactly at :40 in the [study](meter_clock.md). Then restrict `rows` to airport `MMLP` or `MMTJ`. Each airport contributes 120 hours. Does the overall pattern describe both equally well?

## 125. How many matches would change?

If the target moves from :45 to :40, how many hours gain a nearby report and how many lose one? Pair the two choices on the same station and hour. The [grouped table](summary/network_switches.csv) stores those pairs as counts by week.

```python
import csv
from pathlib import Path

with Path("research/summary/network_switches.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

changes = {}
for network in ("SMN", "SEMAR", "IEM"):
    group = [r for r in rows if r["network"] == network]
    gained = sum(int(r["only_40"]) for r in group)
    lost = sum(int(r["only_45"]) for r in group)
    changes[network] = gained - lost
    print(network, gained, lost, changes[network])
```

At SMN you gain 683 matches and lose one. At the airports (IEM) you lose 140 and gain none. The SEMAR count stays the same. Check the `same` and `different` columns. Did the meter time change which SEMAR report would be picked? Next compare the `exact` column in the [weekly results](summary/network_hours.csv) at the two times. Why might an airport observer choose :40 despite fewer matches within five minutes? [Study and chart](meter_networks.md).

## 126. How often does a short log disagree?

Suppose you choose one hour each day for five days. How often would that short log change whether the destination looks likely to gain five calm hours per 40? The [public table](summary/choice_appointments.csv) groups hypothetical schedules by outcome. Each row can stand for thousands of schedules.

Run this from the repository root. Predict which rows should go into the denominator before running it.

```python
import csv
from pathlib import Path

with Path("research/summary/choice_appointments.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def compare(plan, minimum):
    usable = 0
    changed = 0
    for row in rows:
        if row["plan"] != plan or int(row["matched"]) < minimum:
            continue
        count = int(row["schedules"])
        usable += count
        if row["apparent"] != row["reference"]:
            changed += count
    return changed, usable

for plan in ("random", "fixed"):
    changed, usable = compare(plan, 1)
    print(plan, changed, usable, f"{changed / usable:.1%}")
```

The scheduled hours and all available hours disagree in 18.6% of the nonempty random schedules and 18.7% of the nonempty fixed schedules. An empty schedule gives no answer. Try `compare("random", 5)` to keep only complete schedules. Did the disagreement rate change? What fraction of the original schedules survived? Remember that all these combinations come from the same 12 comparisons. [Explore the experiment](report_choice.md).

## 127. Did the same hours survive?

The saved forecast has 379 extra comfortable hours across 21 comparisons. The next forecast has 376. How many of those hours are the same? Try to answer before looking at the overlap column in the [public table](summary/gain_persistence.csv).

Run this from the repository root. Keep the search and departure date fixed. Each setup time is a separate scenario.

```python
import csv
from pathlib import Path

with Path("research/summary/gain_persistence.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def compare(hour):
    row, = [r for r in rows if r["scope"] == "free" and r["first_day"] == "1"
            and int(r["setup"]) == hour]
    saved = int(row["original"])
    kept = int(row["kept"])
    new = int(row["new"])
    return saved, kept + new, kept, saved - kept

for hour in (9, 12, 15):
    saved, latest, kept, gone = compare(hour)
    print(hour, saved, latest, gone, f"{kept / saved:.1%}")
```

At noon, 71 hours dropped out and 68 appeared. The total fell by just three hours. The overlap was 81.3%. Try calculating the share of the **latest** extra hours that both forecasts supported. Which total belongs in the denominator? The numbers here count hours favoring the move. To work out the net gain you also need the hours favoring staying. [Read the example](gain_hours.md).

## 128. Is calm the same as a gain?

Imagine the destination and your current camp both have mild wind. Did driving gain you a calm interval? Start with the [station counts](summary/evidence_groups.csv). Each matched reading has a speed at both ends of the drive. Keep the 14 moves proposed by Monday’s forecast and compare the four forecast groups separately.

```python
import csv
from pathlib import Path

with Path("research/summary/evidence_groups.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def compare(group):
    row, = [r for r in rows if r["sample"] == "moves" and r["view"] == "pooled"
            and r["group"] == group]
    n = int(row["matched"])
    gains = int(row["gains"])
    calm = gains + int(row["both_calm"])
    return n, calm, gains

for group in ("both", "monday", "tuesday", "neither"):
    n, calm, gains = compare(group)
    print(group, n, f"{calm / n:.1%}", f"{gains / n:.1%}")
```

When both forecasts favored moving, 769 of 1,070 pairs showed a calm destination. In 288 of those pairs the starting point was calm too. That leaves 481 gains. Now subtract `losses` from `gains`. Which groups still favor moving on balance? Check why the denominator is `matched` here and what changes when you include missing minutes in the [analysis](gain_evidence.md).

## 129. Where did the error fall?

Imagine one station is always calmer than another. A model could learn that difference while missing every change in weather. Did turning the map around help predict what changes **between weeks**? Use the [error table](summary/bearing_scores.csv) from the project root.

```python
import csv
from pathlib import Path

with Path("research/summary/bearing_scores.csv").open(encoding="utf8") as f:
    scores = list(csv.DictReader(f))

def compare(issue):
    rows = {r["method"]: r for r in scores
            if r["donors"] == "all" and r["issue"] == issue}
    def reduction(key):
        return float(rows["geography"][key]) - float(rows["reverse"][key])
    total = reduction("mse")
    weekly = reduction("week_variation")
    return total, weekly, weekly / total

for issue in ("monday", "tuesday"):
    total, weekly, share = compare(issue)
    print(issue, round(total, 4), round(weekly, 4), f"{share:.0%}")
```

For Tuesday, 0.0360 of the 0.0429 reduction came from tracking how conditions changed between weeks. Try replacing `"week_variation"` with `"pair_bias"`. A negative value means the reversed model did worse on that part. The components can offset one another.

Now open the [drive table](summary/bearing_drives.csv) and find the Tuesday `reverse` row with all donors. Multiply `vs_upwind_low` and `vs_upwind_high` by 60 to get minutes per start. Why would a lower forecast error cost you time? [See the three drives that changed](bearing_control.md#the-three-decisions-that-changed).

## 130. Should we skip the drive?

Suppose the drive still looks worthwhile at noon with slightly stronger wind there and calmer wind here. It also passes with a later setup under the original forecast. With both changes, it falls short. Would staying have helped? Compare two setup times from the [station table](summary/setup_wind_stations.csv).

```python
import csv
from pathlib import Path

with Path("research/summary/setup_wind_stations.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def compare(hour):
    row, = [r for r in rows if r["issue"] == "tuesday" and r["example"] == "split"
            and r["early"] == "12" and int(r["late"]) == hour]
    low, high = [round(60 * float(row[k]), 2) for k in ("stay_low", "stay_high")]
    return int(row["combined"]), low, high

for hour in (13, 15):
    skips, low, high = compare(hour)
    print(hour, skips, low, high)
```

Positive minutes favor staying. At 1 PM, skipping one drive saved 20.25 minutes on average over all 40 starts. At 3 PM, skipping two drives cost 5.25 minutes per start. Try multiplying each average by 40 and dividing by 60. Why did the sign change? [Compare the two trips](setup_wind.md#would-skipping-those-moves-have-helped).

## 131. Would a shorter drive help?

Suppose it's 1 mph calmer here and 1 mph windier there. Of the moves that now fall short, how many could still work if the road was shorter? Use the [public distance trials](summary/wind_distance_detours.csv) from the project root. Keep setup at noon.

```python
import csv
from pathlib import Path

with Path("research/summary/wind_distance_detours.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def compare(extra):
    row, = [r for r in rows if r["scope"] == "both" and r["example"] == "split"
            and r["setup"] == "12" and int(r["extra"]) == extra]
    failed = int(row["proposed"]) - int(row["pass_road"])
    return failed, int(row["shorter"]), int(row["shorter_routes"])

for extra in (10, 25, 50):
    failed, shorter, routes = compare(extra)
    print(f"{extra} extra km. A shorter drive could help {shorter} of {failed} failures on {routes} routes.")
```

For 25 extra kilometres, 157 moves still qualified under the original forecast. The changed wind left 33, so 124 failed. Nine could work on a shorter road. Those nine covered only four ordered routes. Try changing `"split"` to `"windier"` to test 2 mph more wind at the destination alone.

Why does the number of proposals change with the detour? Look at `starts` and `proposed` in each row. The longer drive can already rule out a move before we try any wind change. [Read the comparison](wind_distance.md#a-detour-and-a-change-in-wind).

## 132. Do the last kilometres matter?

Suppose a map starts counting when you reach the road and stops when you leave it. How many drives look short enough only because it skipped those two stretches? Read the [road tests](summary/road_gaps_tests.csv) for the nine cases in the last lesson.

```python
import csv
from pathlib import Path

with Path("research/summary/road_gaps_tests.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def compare(radius):
    row, = [r for r in rows if r["sample"] == "shorter" and r["example"] == "split"
            and r["mode"] == "motor" and int(r["radius"]) == radius]
    fits = int(row["within"])
    roads_only = fits + int(row["gap"])
    return roads_only, fits

for radius in (1, 3):
    before, after = compare(radius)
    print(f"{radius} km around each pin. Roads alone fit {before} drives. Including gaps leaves {after}.")
```

At 1 km, two drives fit either way. At 3 km, three look short enough on roads alone and two remain. Why can matching farther from a pin make the trip look shorter? Try `"opening"` and `"forecast"` in place of `"shorter"` and `"split"`. Check `endpoint` too. A larger radius can turn a missing measurement into a usable one. [Read what the atlas can infer](road_gaps.md#what-the-road-table-measures).

## 133. Can one station count twice?

If both camps have a station nearby, can we tell which camp was calmer? Start with the [grouped distances](summary/drive_stations_distance.csv). Run this from the project root. Use the same 13 routes in every comparison.

```python
import csv
from pathlib import Path

with Path("research/summary/drive_stations_distance.csv").open(encoding="utf8") as f:
    rows = [r for r in csv.DictReader(f)
            if r["sample"] == "fit" and r["inventory"] == "catalog"]

def compare(km):
    row, = [r for r in rows if r["radius"] == str(km)]
    return int(row["both"]), int(row["paired"]), int(row["possible"])

for km in (10, 25, 50):
    both, separate, possible = compare(km)
    print(f"{km} km | both near {both} | separate groups {separate} | best possible {possible}")
```

At 10 km both ends of one route have a station nearby. Why is the second count zero? The same station cannot measure a difference between two places. We also group neighboring stations and those sharing a forecast point.

At 50 km, how much does trying every station pairing help? Compare seven with eight. Now try the `"timed"` inventory. It includes only the 18 stations in the earlier clock study. What else would you check before trusting a station 50 km away? [See the shoreline and timing results](drive_stations.md#matching-the-weather-to-the-pin).

## 134. Did the missing hours come back?

A file arrived every day, yet our first station missed three days of daytime measurements. Could a later download contain those hours? Work from the project root with the public [report counts](summary/station_delay_availability.csv) and [download log totals](summary/station_delay_downloads.csv).

```python
import csv
from pathlib import Path

def read(name):
    path = Path("research/summary") / f"station_delay_{name}.csv"
    with path.open(encoding="utf8") as f:
        return list(csv.DictReader(f))

def compare(reference):
    snapshots = [r for r in read("availability") if r["reference"] == reference]
    snapshots.sort(key=lambda r: r["before_utc"])
    files = [r for r in read("downloads") if r["reference"] == reference]
    received = sum(int(r["successes"]) for r in files)
    first, last = snapshots[0], snapshots[-1]
    return received, int(first["matched"]), int(last["matched"])

for reference in ("same", "different"):
    print(reference, compare(reference))
```

Each tuple gives successful downloads on December 17–21, then matched hours across the 15 study days at the first and last cutoffs. The two stations had five successful downloads apiece in that interval. One stayed at 96 of 120 matches, the other at 120. The labels refer to whether the station shares the camp's forecast point.

Try printing the rows labeled `"gap"`. Why does `minutes` matter? If there were records near the target hour but outside the five-minute allowance, changing the sampling time might help. Here there were no reported minutes in those hours. [Read the limits of that conclusion](station_delay.md#what-the-receipts-establish).

## 135. How early was the warning?

The latest report advanced, but it was already several hours old. How much sooner would we have noticed by checking its age? Use the [detection times](summary/report_lag_detection.csv) and [follow-up counts](summary/report_lag_windows.csv) from the project root.

```python
import csv
from datetime import timedelta
from pathlib import Path

def read(name):
    with Path(f"research/summary/report_lag_{name}.csv").open(encoding="utf8") as f:
        return list(csv.DictReader(f))

def compare(rule):
    first, = [r for r in read("detection") if r["rule"] == rule]
    flagged, = [r for r in read("windows") if r["sample"] == "all"
                and r["rule"] == rule and r["result"] == "signal"]
    lead = timedelta(seconds=int(first["lead_seconds"]))
    resolved = int(flagged["downloads"]) - int(flagged["unresolved"])
    return lead, resolved, int(flagged["stations"])

for rule in ("over_6h", "no_advance", "existing"):
    lead, files, stations = compare(rule)
    print(rule, "earlier by", lead, "| files with follow-up", files, "| stations", stations)
```

For the six-hour rule, the lead is 20 hours, 18 minutes and 46 seconds. Why subtract unresolved files? We cannot tell what the next six hours contained without a later receipt. Even the three delayed files with follow-up came from just one station during the same episode. Try `"over_3h"` and `"over_12h"`. How much evidence is there for choosing a precise threshold? [See the study](report_lag.md#how-often-did-the-check-help).

## 136. How many moves would show a warning?

If four map estimates exceed the wind limit for one move, the camper sees one warning. How many moves would trigger it? Run this from the project root using the [grouped trip counts](summary/road_gaps_trips.csv). Use the original forecast before any changes to wind or travel assumptions.

```python
import csv
from pathlib import Path

with Path("research/summary/road_gaps_trips.csv").open(encoding="utf8") as f:
    rows = {r["category"]: r for r in csv.DictReader(f)
            if r["sample"] == "opening" and r["example"] == "forecast"}

def counts(column):
    return {name: int(rows[name][column])
            for name in ("over", "mixed", "within", "missing")}

moves = counts("cases")
total = int(rows["all"]["cases"])
assert sum(moves.values()) == total
print(moves, f"{moves['over'] / total:.1%} warned")
print(counts("routes"), "distinct routes overall", rows["all"]["routes"])
```

The warning applies to 14 of 181 moves, or 7.7%. Nine proposals have missing measurements. Counting every quiet result as a fit would also misclassify 19 mixed results.

Why do the four route counts sum to 29 when there are only 21 routes? One route can appear on several forecasts. A stronger predicted wind advantage allows a longer drive, so the same road can fit one week and exceed the limit the next. Try `counts("issues")`. [How the road tests work](road_gaps.md#what-the-road-table-measures).

## 137. When does the road change the answer?

Start with 19 proposals for which only the tests allowing unpaved roads beyond the camp approaches fit. Suppose the starting camp is 1 mph calmer and the destination 1 mph windier. How many moves would still pass the direct test? How many also fit at least one map estimate?

Use the [grouped counts](summary/road_sensitivity.csv) from the project root. Each row summarizes one outcome under one wind scenario.

```python
import csv
from pathlib import Path

with Path("research/summary/road_sensitivity.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def remaining(unit, example="split"):
    counts = {r["category"]: int(r[unit]) for r in rows
              if r["group"] == "mixed" and r["example"] == example}
    start = counts["all"]
    direct_pass = start - counts["direct"]
    assert direct_pass == counts["over"] + counts["any_fit"] + counts["missing"]
    return start, direct_pass, counts["any_fit"]

for unit in ("cases", "combinations"):
    print(unit, remaining(unit))
```

The first line gives **19 → 7 → 3**. The seven pass the wind tests at direct distance, but four have no map estimate within their new limit. The second line gives **14 → 6 → 2** after counting each forecast, route and departure timing once across the two filters.

Try `remaining("cases", "calmer")` for 2 mph calmer wind at the starting camp alone. Why would subtracting counts of distinct routes be misleading? A route can pass on one issue and fail on another. The route sets can overlap. [Read the study](road_sensitivity.md#what-changed-with-the-wind).

## 138. How many false alarms?

Suppose we issued a warning whenever the 1 mph example removed the last road estimate inside the wind limit. Would that tell us which moves the **next forecast** would still support? Try the [prediction table](summary/road_followup_prediction.csv) from the project root.

```python
import csv
from pathlib import Path

with Path("research/summary/road_followup_prediction.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def compare(unit, cost_of_miss=1):
    errors = {}
    for row in rows:
        if row["unit"] != unit:
            continue
        missed = int(row["missed_loss"])
        false = int(row["false_warning"])
        errors[row["method"]] = missed * cost_of_miss + false
    return errors

for unit in ("cases", "combinations"):
    print(unit, compare(unit))
```

The persistence rule expects the fit to last. It misses 27 losses and gives zero false warnings. The 1 mph example misses only four but gives 57 false warnings, for 61 errors. Counting the same forecast, route and departure timing once across filters gives **17 versus 36**.

Try `compare("cases", cost_of_miss=3)`. The ordering flips. The example now costs 69 points versus 81 for persistence. Three points for a missed loss is a hypothetical preference. These costs say nothing about actual wind, road safety or how much a journey is worth. [See the study](road_followup.md#which-updates-count).

## 139. What does the road check add?

Two predictions made 21 mistakes each. Did they flag the same trips? Use the [three-forecast table](summary/road_history_prediction.csv) from the project root. Start with one row per prediction rule after duplicate results across search filters have been removed.

```python
import csv
from pathlib import Path

def road_effect(unit="combinations"):
    path = Path("research/summary/road_history_prediction.csv")
    with path.open(encoding="utf8") as f:
        rules = {row["method"]: row for row in csv.DictReader(f)
                 if row["unit"] == unit}
    wind = rules["previous_direct"]
    roads = rules["previous_road"]
    assert wind["matched"] == roads["matched"]
    for row in (wind, roads):
        assert int(row["missed_loss"]) + int(row["false_warning"]) == int(row["errors"])
    extra_hits = int(roads["detected_loss"]) - int(wind["detected_loss"])
    extra_false = int(roads["false_warning"]) - int(wind["false_warning"])
    return extra_hits, extra_false

print(road_effect())
print(road_effect("cases"))
```

The results are **(1, 1)** and **(2, 2)**. The earlier road rule keeps every warning from the direct test and adds warnings when even the shortest estimate exceeds the earlier limit. This nesting lets us interpret the differences as extra warnings. Two unrelated prediction rules could have the same totals while disagreeing about many individual trips.

Check your answer against `added_by_road` in the [coverage table](summary/road_history_coverage.csv). Why are there only 56 distinct comparisons here when the previous exercise had 59? Three lacked an earlier forecast. Including those as quiet predictions would give the rule credit or blame for evidence it never had. [Read the study](road_history.md#how-much-independent-evidence-is-there).

## 140. Which forecasts arrived on time?

The [weekly study](weekly.md) needs three forecasts for the same drive. Can a later opening hour make enough difference to study? Try the [December rehearsal table](summary/weekly_rehearsal.csv) from the project root.

```python
import csv
from pathlib import Path

with Path("research/summary/weekly_rehearsal.csv").open(encoding="utf8") as f:
    dates = list(csv.DictReader(f))

def ready(hours):
    field = f"by_{hours}h"
    return {row["issue"] for row in dates if row[field] == "triple"}

early, later = ready(12), ready(16)
print(len(early), len(later))
print(sorted(later - early))

matched = [r for r in dates if int(r["matched"]) > 0]
def excess(row):
    return int(row["previous_road_errors"]) - int(row["persist_errors"])

rates = [excess(r) / int(r["matched"]) for r in matched]
equal_dates = sum(rates) / len(rates)
pooled = sum(excess(r) for r in matched) / sum(int(r["matched"]) for r in matched)
print(round(equal_dates * 100, 2), round(pooled * 100, 2))
```

Two dates had all three files by the earlier deadlines. Six did by the later ones. Set subtraction identifies December 18, 19, 20 and 30. Missing files stay missing.

The last line gives **6.39** and **6.25** percentage points. Both describe additional errors from the prior road rule compared with persistence. The first gives each contributing opening date the same influence. The second gives a day with nine comparisons more influence than one with two. Which value would change if you duplicated every row from a single day's underlying trips?

The prospective study gives each contributing **week** equal influence. The December dates overlap and are only a rehearsal. Empty dates stay in the coverage table. Giving them zero errors in a mean rate would reward missing evidence.

## 141. When does a report become archived?

You open the map at 19 UTC and leave it offline. How many camp pins refer to a report at least 24 hours old by 01 UTC the next morning? Start with the [daily counts](summary/station_age.csv). Run this from the project root.

```python
import csv
from pathlib import Path

with Path("research/summary/station_age.csv").open(encoding="utf8") as f:
    dates = list(csv.DictReader(f))

layers = [r for r in dates if r["checked_utc"]]
print(len(layers), len(dates) - len(layers))

def archived(hours, unit):
    return [int(r[f"archived_{unit}_{hours}h"]) for r in layers]

pins = archived(6, "pins")
stations = archived(6, "stations")
print(sum(archived(0, "pins")), sum(pins), sum(stations))

half = [r["date_utc"] for r, count in zip(layers, pins)
        if 2 * count >= int(r["camp_pins"])]
print(half)
```

There were **12** usable dates and **5** without a check by the opening hour. Keeping a missing date as a zero would imply every pin had a recent report.

Across 744 pin-days, the count with archived reports rises from **8 to 344**. The same six-hour column counts just **100** archived station-days. Several pins can use the same instrument. A map designer cares about how many pins are affected. Someone evaluating observations needs to know how many distinct readings those pins represent.

Six dates reach the halfway mark. Change both six-hour calls to four hours and run the example again. You should find three dates. Why can a fresh forecast leave that list unchanged? [Review the separate clocks](station_age.md).

## 142. How old is the best pair?

Suppose one station reported at 10 AM and the other at 10:04 AM. They pass a five-minute matching rule. At 11:02 AM the first report is already 62 minutes old. To require two readings from the past hour, check the **older** one.

Try the [age table](summary/station_pairs_age.csv) from the project root. Each row counts every match up to an age limit. How many additional matches do we get by allowing older readings?

```python
import csv
from pathlib import Path

with Path("research/summary/station_pairs_age.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def compare(radius):
    selected = [r for r in rows if int(r["radius_km"]) == radius]
    previous = 0
    print("hours  total  added  pairs")
    for row in sorted(selected, key=lambda r: int(r["hours"])):
        count = int(row["route_days"])
        print(f"{row['hours']:>5}  {count:5}  {count - previous:5}  {row['pairs']:>5}")
        previous = count

compare(25)
```

Read each line as maximum age in hours, total matched route dates, newly included route dates and distinct station pairs. For 25 km the totals are **0, 6, 12 and 14**. Raising the age limit from two hours to three adds six matches. Going from three hours to six adds only two. Adding the totals would count some dates several times.

Try `compare(50)`. The first line now shows three matched route dates but only one station pair. Why would treating all three as independent measurements overstate the evidence? [See how the stations were assigned](station_pairs.md).

## 143. Where did the drive appear?

In one search the top wind pick was too far away. The drive the planner wanted checked appeared second. To count how often a suggested drive appeared anywhere on a card, which number should we divide by? Try the 33 possible moves first. The other 607 searches had no drive to find.

Run this from the project root with the [public table](summary/pick_fit.csv). No map or weather download is needed.

```python
import csv
from pathlib import Path

with Path("research/summary/pick_fit.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def visibility(days, metric="daytime"):
    views = {r["view"]: r for r in rows
             if int(r["days"]) == days and r["metric"] == metric}
    previous = None
    for name in ("wide", "near", "near_free"):
        row = views[name]
        found = sum(int(row[k]) for k in ("one", "two", "three"))
        moves = int(row["move"])
        if previous is not None:
            assert int(row["paired"]) == moves
            assert previous + int(row["gained"]) - int(row["lost"]) == found
        print(name, found, "of", moves)
        previous = found

visibility(5)
```

Expect **25 of 33**, **33 of 33** and **33 of 33**. The three lines follow the same possible moves. Reading the last line alone hides the eight drives that became visible when we narrowed the map. The check uses gains and losses separately because equal totals can hide different camps.

Now try `visibility(2, "general")`. The last line stops one short. Inspect `peer` and `hidden` for that row. Would you count the match if the card showed a different entrance with the same forecast? [See the comparison](pick_fit.md).

## 144. Would another drive fit?

A less windy destination can require more driving than the gain justifies. Suppose we check another camp. Which searches could actually tell us whether that would help?

Run this from the project root with the [road counts](summary/card_roads_tests.csv). Hold the date span, view, entrance radius and surface policy fixed. Each row counts a starting camp and forecast once, even when two alternatives fit.

```python
import csv
from pathlib import Path

with Path("research/summary/card_roads_tests.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def alternatives(days, scenario):
    row = next(r for r in rows if int(r["days"]) == days
               and r["view"] == "near" and r["scenario"] == scenario)
    paired = int(row["paired"])
    over = int(row["lead_over"])
    other = int(row["other_fits"])
    assert 0 <= other <= over <= paired
    if over == 0:
        return "No over-limit leader to compare"
    return f"{other} of {over} had another drive that fit"

print(alternatives(5, "broad_1"))
print(alternatives(5, "local_1"))
```

Both settings use the same seven comparable searches and a 1 km radius around each pin. With unpaved roads allowed throughout, all seven leading drives fit. With those roads allowed only near the camps, three leading drives go over the limit. The two answers are **no opportunity** and **0 of 3**. Dividing either result by seven would answer a different question.

Try `alternatives(7, "broad_3")`. Why is one opportunity too little to decide whether changing camps is generally worthwhile? [Read the paired comparison](card_roads.md).

## 145. How many entrances need checking?

One drive can have a missing road match at both ends. The same camp can appear in several drives. Predict which count will be largest among affected drives, missing matches and distinct pins.

From the repository root, run this with Python's standard library.

```python
import csv

with open("research/summary/road_ends.csv", encoding="utf-8", newline="") as file:
    rows = {int(row["days"]): row for row in csv.DictReader(file)}

def entrances(days):
    row = rows[days]
    one_end = int(row["start"]) + int(row["destination"])
    both = int(row["both"])
    drives = one_end + both
    matches_missing = one_end + 2 * both
    assert drives + int(row["other"]) == int(row["cases"])
    assert matches_missing == int(row["uses"])
    return drives, matches_missing, int(row["pins"])

print(entrances(2))
```

You should see **(21, 30, 4)**. Nine drives each contribute a second missing match. If you were checking entrances in the field, the distinct pin count would help you plan where to look. You need the underlying site identities to count distinct pins, so the public table supplies that total.

Try `entrances(5)` and `entrances(7)`. Which result shows that a single drive could require checking two different places? [Read about the road evidence](road_ends.md).

## 146. Which two entrances would you check?

Suppose you can check two places. Do you choose the pair that appears in the most incomplete comparisons, or the pair that covers **every missing end** of the most comparisons? When a drive needs both entrances checked, those questions can have different answers.

Run this from the repository root. Each row describes a possible selection. The table keeps the campsite names private.

```python
import csv

with open("research/summary/entrance_choices.csv", encoding="utf-8", newline="") as file:
    rows = [{k: int(v) for k, v in row.items()} for row in csv.DictReader(file)]

def leaders(size, measure):
    choices = [row for row in rows if row["size"] == size]
    best = max(row[measure] for row in choices)
    return [(row["any_end"], row["full"], row["routes"])
            for row in choices if row[measure] == best]

print(leaders(2, "any_end"))
print(leaders(2, "full"))
print(leaders(2, "routes"))
```

The first pair appears in 18 comparisons but covers every missing end in only nine. The next appears in 15 and covers all 15. The last line keeps both choices because each covers four distinct routes, counting a drive and its reverse together.

Try `leaders(1, "any_end")`. Subtract the second number from the first to find how often the other end still needs a check. [Explore the sensitivity to repeated forecasts](entrance_pairs.md).

## 147. Do the same hours still favor moving?

An update can keep enough comfortable time for a drive while changing when you would enjoy it. How many proposals kept enough hours in both forecasts? How many also kept the exact set of hours that favored moving?

Use the public [follow-up table](summary/shared_followup.csv). Run this from the repository root with Python's standard library.

```python
import csv

with open("research/summary/shared_followup.csv", encoding="utf-8", newline="") as file:
    rows = list(csv.DictReader(file))

def compare(group, setup):
    row, = [r for r in rows if r["group"] == group and int(r["setup"]) == setup]
    updates = int(row["comparable"])
    enough = int(row["retained"])
    same_hours = enough - int(row["changed"])
    return updates, enough, same_hours

for hour in (9, 12, 15):
    print(hour, compare("repeated", hour))
```

At noon you should see **(8, 6, 1)**. Of eight trips with usable updates, six gained enough time twice. Only one of those six had exactly the same favorable hours. `changed` counts only cases that still gained enough time, so subtract it from `retained`.

Try `compare("five", 12)`. Then compare `full_pass` with `full` for that row. Why can the planner favor staying even when moving offers plenty of extra hours? [Read the results](shared_hours.md).

## 148. Would an earlier warning have helped?

Imagine warning the driver whenever the previous forecast disagrees with a proposed drive. How often would that catch a later change? How often would it interrupt someone whose drive still qualifies?

Use the public [warning counts](summary/drive_signals.csv) from the repository root. The `short` row contains moves that failed the next check. The `pass` row contains moves that kept qualifying. Use `available` in both rows because the previous forecast was missing for one drive.

```python
import csv
from pathlib import Path

path = Path("research/summary/drive_signals.csv")
with path.open(encoding="utf-8", newline="") as stream:
    rows = list(csv.DictReader(stream))

def warnings(sample, rule):
    counts = {}
    for row in rows:
        if row["sample"] == sample:
            counts[row["result"]] = (int(row[rule]), int(row["available"]))
    return counts

print(warnings("drives", "previous"))
print(warnings("drives", "minimum_matched"))
```

For `previous`, expect **5 of 5** changes caught and **2 of 8** still-qualifying drives flagged. For `minimum_matched`, flag a trip with exactly three qualifying days. That catches **4 of 5** and flags **5 of 8** still-qualifying drives.

Try `warnings("cells", "previous")`. Two proposals used the same forecast cells on the same dates. After counting that pair once, how many changes remain? [Check the study](drive_changes.md) and consider why agreement between forecasts cannot tell us which camp actually had calmer weather.

## 149. When is the newer forecast right?

You can get closer to the true difference in wind speed and still pick the wrong station. Suppose the first location is 1 mph calmer. Monday predicted it would be 4 mph calmer. Tuesday predicted it would be 1 mph windier. The error fell from 3 mph to 2 mph, but only Monday picked the calmer spot.

Use Python from the repository root to check this tradeoff in the [autumn comparisons](summary/daily_methods.csv). The rows cover the same station pairs and dates. `hit` counts correct choices, `n` counts comparisons with usable readings and `mae` gives the average absolute error in the predicted difference in mph.

```python
import csv
from pathlib import Path

path = Path("research/summary/daily_methods.csv")
with path.open(encoding="utf-8", newline="") as stream:
    rows = {(r["group"], r["method"]): r for r in csv.DictReader(stream)}

def compare(group):
    for method in ("monday", "tuesday", "sunday", "october", "corrected"):
        row = rows[group, method]
        hits, n = int(row["hit"]), int(row["n"])
        error = float(row["mae"])
        print(f"{method:10}  {hits}/{n}  {hits/n:.1%}  {error:.2f} mph")

compare("all")
compare("switch")
```

Across all 96 comparisons, the error in the wind difference fell from **4.15 to 4.10 mph**. Correct choices fell from **61 to 58**. When the forecast switched, Tuesday fixed seven choices and lost ten. Try `compare("agree")`. Why do the first two rows have identical hit rates but different errors?

The October correction used readings at the same instruments. Look at [the four station pairs](daily_order.md#what-did-the-local-correction-learn). Which pair changes your conclusion about the value of that correction when compared with always picking the station that was calmer in October?

## 150. Why did every choice stay the same?

**Five minutes · Python standard library.** Imagine two stations with forecast speeds of 8 and 12 mph. Multiply both by 0.5 and add 3 mph. You now have 7 and 9 mph. The gap shrank from four to two, and the same station is calmer. Predict what happens to the daily choice if the amount you add varies by hour but is the same at both stations.

From the repository root, compare [hourly speed errors](summary/transfer_hours.csv) with [daily choices](summary/daily_transfer.csv). Each model trained on the opposite end of Baja. The original forecast needs no training.

```python
import csv
from pathlib import Path

def read(name):
    with (Path("research/summary") / f"{name}.csv").open(encoding="utf8") as f:
        return list(csv.DictReader(f))

def compare(run):
    hours = {r["method"]: float(r["mae"]) for r in read("transfer_hours")
             if r["issue"] == run and r["sector"] == "all"}
    rows = {r["method"]: r for r in read("daily_transfer")
            if r["issue"] == run and r["view"] == "all" and r["rule"] == "main"}
    print("method      mph error    right   fixed   lost")
    for method in ("raw", "clock", "direction", "both", "reverse"):
        r = rows[method]
        fixed, lost = int(r["fix_raw"]), int(r["lose_raw"])
        assert int(r["hit"]) == int(rows["raw"]["hit"]) + fixed - lost
        print(f"{method:10} {hours[method]:10.3f} {r['hit']:>8} {fixed:7} {lost:6}")
    return rows

tuesday = compare("tuesday")
```

The speed and time model (`clock`) cut hourly error by 0.352 mph. It fixed zero choices and lost zero. Now compare direction with terrain and ocean added (`both`). They both scored 56, but did they always pick the same station? Look at `tuesday["both"]["fix_direction"]` and `tuesday["both"]["lose_direction"]`. Each is one.

Try `compare("monday")` for an earlier forecast of exactly the same dates. Open [Wind research](operations.md#wind-research), choose **Extra wind at chosen station** and compare the last two rows. How could fewer correct choices still mean less extra wind? [Study and explanation](daily_transfer.md#smaller-errors-unchanged-decisions).

## 151. What changes when you save again?

**Five minutes · Standard Python.** A meter reading ends at 11:40. You tap Save two minutes later. Storage fails. Fifteen minutes later, what hour would a fresh entry use? Now start at 11:45. The five-minute difference can matter.

Read the [storage replay](summary/log_recovery.csv) from the repository root. Each row compares two forecasts for the same camps. The first belongs to the original check-in. The second would be attached to a new impression when storage recovered. **Retry save** preserves the first entry.

```python
from pathlib import Path
import csv

with Path("research/summary/log_recovery.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def compare(state, minute, delay):
    row, = [r for r in rows if r["state"] == state
            and int(r["minute"]) == minute and int(r["delay"]) == delay]
    both = int(row["both"])
    paired = both * int(row["camps"])
    assert paired == int(row["paired"])
    changes = int(row["changed_band"])
    print(state, minute, delay, f"{changes}/{paired} crossed 80 ({changes / paired:.1%})")
    return changes, paired

compare("BC", 40, 15)
compare("BC", 45, 15)
compare("BC", 45, 90)
```

The first save would be at 11:42. A fresh entry at 11:57 still uses the 11 AM target. At 11:47 plus fifteen minutes, it uses noon. In the northern replay, **0 of 810** paired camp-hours changed bands in the first case and **65 of 780** in the second.

Try `compare("BCS", 45, 90)`. Why use the number of hours with forecasts both times as the starting point? If one is missing, you cannot tell whether the two scores would have been on opposite sides of 80. These comparisons reuse weather across camps. [See which hours were missing](log_recovery.md#what-changed-in-the-replay).

## 152. Which check-ins should be restored?

**Five minutes · Standard Python.** Two reports at the same camp in the same hour can describe different things. In this [synthetic example](log_transfer.md), the first records how the wind felt and the second can include a measurement. A restore checks the ID and contents. A research summary then chooses which readings to count.

From the repository root, use the [public counts](summary/log_transfer.csv) to calculate how many new entries a phone should save. Each row is a fresh simulation using an earlier version of the wind log.

```python
import csv
from pathlib import Path

with Path("research/summary/log_transfer.csv").open(encoding="utf8") as f:
    rows = list(csv.DictReader(f))

def inspect(row):
    distinct = int(row["unique"])
    here = int(row["already"])
    missing = distinct - here
    assert missing == int(row["added"])
    first = int(row["first"])
    meters = int(row["meters"])
    print(row["revision"], missing, "to restore,", first, "first impressions,", meters, "readings")
    return missing, first, meters

old = inspect(rows[0])
recent = inspect(rows[-1])
```

In the last example, 14 of 56 entries are already present. Restoring 42 leaves 56. The overlapping file adds no new IDs. The 28 first impressions contain no meter readings. All 28 measurements came later in their hour.

Try `inspect(rows[2])`. The number of impressions is unchanged from the latest example, but the number of measurements drops to zero. That version could record private pins and had no meter field. Missing measurements tell you nothing about how calm it was.

## 153. How late can you set up?

Imagine staying would give you one comfortable hour in two days. At the other camp, six hours qualify on the drive date and two on the next date. Would you move if you could start spending time outside at 2 PM? What about 3 PM?

Use the first full hour you have free. The list holds start times, so 14 represents 2 to 3 PM. Run this in ordinary Python.

```python
first_day = [9, 10, 11, 12, 13, 14]
second_day = 2
stay = 1
minimum = 2

def extra_hours(setup):
    usable = [hour for hour in first_day if hour >= setup]
    return len(usable) + second_day - stay

gains = {hour: extra_hours(hour) for hour in range(9, 18)}
on_time = [hour for hour, gain in gains.items() if gain >= minimum]
print(gains)
if on_time:
    last = max(on_time)
    print("Last setup hour", last)
    print("Extra hours if on time", gains[last], "to", gains[9])
else:
    print("Stay for this comparison")
```

At 2 PM, one hour remains on the first day. Add two tomorrow and subtract the hour you would have had by staying. The gain is two, exactly enough. At 3 PM, the gain is one. The [atlas](setup_range.md) shows 2–7 hours in the headline and 1–7 when you include late arrivals.

Try changing `stay` to 2. Which hour becomes the deadline? Then remove 12 from the list. Why do noon and 1 PM give the same result? This exercise assumes the other wind and distance tests already passed.

## 154. Which higher picks would you drive to?

Suppose the map shows a better wind score and you expect to set up by noon. How many alternatives give you more comfortable time? How many also meet the other move tests?

Run this from the repository root. The [public table](summary/map_drive.csv) contains counts. Each row summarizes a separate combination of ranking and stay length.

```python
import csv
from pathlib import Path

path = Path("research/summary/map_drive.csv")
with path.open(encoding="utf8", newline="") as file:
    rows = list(csv.DictReader(file))

def breakdown(days, metric="daytime"):
    row, = [r for r in rows if int(r["days"]) == days and r["metric"] == metric]
    total = int(row["comparable"])
    gain = int(row["noon_gain"])
    enough = int(row["noon_minimum"])
    passes = int(row["noon_pass"])
    assert 0 <= passes <= enough <= gain <= total
    return {
        "no gain": total - gain,
        "some gain, too few hours": gain - enough,
        "enough hours, another test fails": enough - passes,
        "passes at direct distance": passes,
    }

counts = breakdown(5)
print(counts)
print("Cards compared", sum(counts.values()))
```

You should find 97 cards with no gain, 89 gaining too few hours, 130 with enough hours but a different problem, and 38 that pass. Together they account for all 354 comparable higher picks. The 559 outside the fee filter never entered that calculation.

Try `breakdown(2)` and `breakdown(5, "general")`. Why would dividing the passing count by 640 searches answer a different question? One search can show several passing cards. [Review the study](map_drive.md).

## 155. How much can missing updates change the answer?

Suppose every timely forecast kept the five extra hours you hoped for. Would you tell someone that every forecast did? Use the [published counts](summary/drive_retention.csv) to put a range around what we know. Run this from the repository root.

```python
import csv
from pathlib import Path

path = Path("research/summary/drive_retention.csv")
with path.open(encoding="utf8", newline="") as file:
    rows = list(csv.DictReader(file))

def follow_up(group, view="all"):
    row, = [r for r in rows if r["group"] == group and r["view"] == view]
    total = int(row["n"])
    checked = int(row["measured"])
    kept = int(row["retained"])
    unknown = total - checked
    assert 0 <= kept <= checked <= total
    return kept, checked, unknown, kept / total, (kept + unknown) / total

for group in ("passed", "largest", "other"):
    kept, checked, unknown, low, high = follow_up(group)
    print(group, f"{kept}/{checked} kept", unknown, "unknown", f"{low:.0%} to {high:.0%}")
```

The planner kept 25 of 25 measured gains. Its 13 unknown results leave a range from 25/38 to 38/38. The largest-gains rule kept 24 of 25 with the same number unknown. Why does the lower bound use 38 as the denominator?

Try `follow_up("passed_only")` and `follow_up("largest_only")` to remove shared picks. Then compare `follow_up("passed", "first")` with `follow_up("other", "first")`. This keeps the earliest proposal per forecast cell pair and travel date in each group. Can two different start dates still share weather? [Read the comparison](drive_retention.md).

## 156. How much does a move cost?

A forecast rule suggests driving 14 times in 40 starts. If the effort of one drive feels like giving up five extra hours outside, should we subtract five hours from every start?

Try this with the [public comparison](summary/gain_minimum.csv) from the repository root. The recorded gains already account for the first three hours spent driving and setting up. The extra cost lets you put a value on the inconvenience.

```python
import csv
from pathlib import Path

with Path("research/summary/gain_minimum.csv").open(encoding="utf8", newline="") as file:
    rows = list(csv.DictReader(file))

def value(minimum, effort=0, method="raw", sector="all"):
    row, = [r for r in rows if r["day"] == "monday" and r["omit"] == "none"
            and r["sector"] == sector and r["method"] == method
            and int(r["minimum"]) == minimum]
    moves, starts = int(row["moves"]), int(row["starts"])
    charge = effort * moves / starts
    return (moves, float(row["low"]) - charge, float(row["high"]) - charge)

for minimum in (5, 8, 12):
    for effort in (0, 5):
        moves, low, high = value(minimum, effort)
        print(minimum, effort, moves, f"{low:+.2f} to {high:+.2f} h per start")
```

The five-hour minimum gives 14 moves. The extra cost averages 70 / 40 = 1.75 hours per start. The range falls from +0.57 to +1.15 hours to −1.18 to −0.60. Staying always gives zero change. The range reflects missing reports.

Try `value(12, sector="north")` and `value(12, sector="south")`. Why would averaging those answers equally misrepresent the combined result? The north has ten starts and the south has thirty. Then try `value(5, 5, "local_offset")`. What extra data would you need at a new beach? [Read the study](gain_size.md).

## 157. Which check caught more shortfalls?

The cutoff check found 11 later shortfalls and the smallest starting gains found 13. Did they identify different trips? Use the [public counts](summary/score_margin.csv) from the repository root. Each row describes the same five-day setup. We keep all proposals here, including repeat appearances of a route.

```python
import csv
from pathlib import Path

with Path("research/summary/score_margin.csv").open(encoding="utf8", newline="") as file:
    rows = list(csv.DictReader(file))

def counts(view):
    row, = [r for r in rows if r["group"] == "all"
            and r["first"] == "0" and r["view"] == view]
    return int(row["n"]), int(row["measured"]), int(row["lost"])

for method, unique in [("flag", "flag_only"), ("smallest", "smallest_only")]:
    total = counts(method)
    shared = counts("both")
    exclusive = tuple(a - b for a, b in zip(total, shared))
    assert exclusive == counts(unique)
    n, checked, lost = exclusive
    print(method, f"{lost} shortfalls in {checked} updates", n - checked, "unknown")
```

Both methods selected 36 comparisons. Of the 26 they shared, 23 had timely updates and ten fell short. Among the ten unique to each method, one cutoff selection and three small-gain selections fell short.

Try `counts("clear")`. How many of those opening gains had no timely update? Why would treating every missing update as a successful forecast change the comparison? [Read the study](score_margin.md).

## 158. Which trips changed at four days?

The same 38 drives gave 27 passes over three days and 24 over four. Did just three trips change? In [this table](summary/short_patterns.csv) each row groups trips with the same pattern. A 1 means the forecast passed all tests for that length. Use `first = 0` to include repeats. Run from the repository root.

```python
import csv
from pathlib import Path

with Path("research/summary/short_patterns.csv").open(encoding="utf8", newline="") as file:
    patterns = list(csv.DictReader(file))

def changes(first=0):
    trips = [r for r in patterns if int(r["first"]) == first]
    def count(before, after):
        return sum(int(r["n"]) for r in trips
                   if int(r["three"]) == before and int(r["four"]) == after)
    kept = count(1, 1)
    lost = count(1, 0)
    gained = count(0, 1)
    neither = count(0, 0)
    return kept, lost, gained, neither

kept, lost, gained, neither = changes()
print("Three days", kept + lost, "Four days", kept + gained)
print("Changed", lost + gained, "Net change", gained - lost)
```

Six stopped passing and three started passing. Nine changed, even though the total fell by only three. Try `changes(1)` to keep only the first forecast for each ordered pair of model points and start date. How many still change? The [study](short_stay.md) explains why the weather can overlap even after that step.

## 159. Which moves did the rule actually stop?

Imagine two places have four days of forecasts. Two of those days look much better at the destination. The planner asks for three. If the drive is also too long, removing the three-day requirement will make no difference. How many moves depended on that one check?

Use the public [blocked moves table](summary/better_veto.csv). The rows called `all` count moves with enough extra hours but too few better days. The rows called `alone` count the subset that passed every other planner test. Predict which group lost time in light wind overall, then run this from the repository root.

```python
import csv
from pathlib import Path

with Path("research/summary/better_veto.csv").open(encoding="utf8") as stream:
    rows = list(csv.DictReader(stream))

def blocked(issue, days):
    return {r["group"]: r for r in rows
            if r["issue"] == issue and int(r["days"]) == days
            and r["sector"] == "all" and r["omit"] == "none"}

sample = blocked("monday", 4)
for group in ("all", "alone"):
    row = sample[group]
    print(group, "Moves", row["moves"], "Hits", row["met"], "Losses", row["loss"])
    print("Hours if taken", round(float(row["low"]), 2), "to", round(float(row["high"]), 2))

other = int(sample["all"]["moves"]) - int(sample["alone"]["moves"])
print("Moves blocked by another test too", other)
```

Five of the eight moves also failed another test. Taking all eight would have lost time. Taking only the three that passed the other checks would have gained time overall. To measure the effect of **blocking** those three moves per start, divide their total hours by 40 and change the signs. Why does the high end become the low end? Try `blocked("tuesday", 5)` and compare with [the study](better_days.md).

## 160. Was setup time the deciding factor?

The forecast gives two better days out of four. That falls one day short of the planner’s majority requirement. Would changing this one rule make the drive qualify? Try it with the [public summary](summary/stay_time.csv) from the repository root.

```python
from pathlib import Path
import csv

with Path("research/summary/stay_time.csv").open(encoding="utf8") as stream:
    stays = list(csv.DictReader(stream))

def four_days(first=0):
    result = {}
    for r in stays:
        if int(r["days"]) != 4 or int(r["first"]) != first:
            continue
        tied = int(r["tie"])
        other = int(r["tie_other"])
        late = int(r["tie_setup"])
        remaining = tied - other - late
        assert remaining == int(r["tie_clear"])
        result[int(r["setup"])] = remaining
    return result

counts = four_days()
print("Enough hours after noon setup", counts[12])
print("Enough hours after 3 PM setup", counts[15])
print("Lost to the later setup", counts[12] - counts[15])
```

Of 90 leading alternatives with two better days, 78 failed another check. All 12 remaining drives had enough hours at noon. By 3 PM only nine did. Each row uses the same starting choices, so adding the rows would count the same comparison repeatedly. Try `four_days(1)` to keep just the earliest forecast per starting camp and local start date. Does the size of the drop change? The [study](stay_time.md) explains the road estimates and the remaining uncertainty.

## 161. Did the afternoon cover the morning?

You could stay at a windy camp or drive to a calmer one and get set up by noon. Which hours should count on each side? Try the [public totals](summary/afternoon_hours.csv) from the repository root. Each passing ten-minute reading counts as one sixth of an hour. Start with the same 14 moves in every row.

```python
from pathlib import Path
import csv

with Path("research/summary/afternoon_hours.csv").open(encoding="utf8") as stream:
    rows = list(csv.DictReader(stream))

def arrival(sector="all"):
    parts = {}
    for row in rows:
        if (row["sector"], row["omit"], row["issue"], row["method"], row["screen"]) != (
            sector, "none", "monday", "raw", "original"
        ):
            continue
        moves = int(row["moves"])
        parts[row["part"]] = (int(row["low6"]), int(row["high6"]))
    morning = parts["morning"]
    afternoon = parts["afternoon"]
    day = (morning[0] + afternoon[0], morning[1] + afternoon[1])
    assert day == parts["first"]
    return tuple(round(total / (6 * moves), 2) for total in day)

print("First-day hours per move", arrival())
print("North", arrival("north"))
print("South", arrival("south"))
```

The morning costs 105 to 111 passing readings. The afternoon adds 94 to 102. Even the most favorable combination leaves three fewer readings across the 14 moves. The time windows are disjoint, so you can add their lower bounds and their upper bounds separately. What would go wrong if you averaged the two regional means with equal weights? Check the number of drives in each. The [study](first_afternoon.md) also shows why a missing report used in both directions must keep the same value.

## 162. Can a shared wind correction change a decision?

Imagine five hours with a 9 mph forecast at home and 8 mph away. Both places have identical wind the rest of the time. For this example the morning spent traveling would have been too windy at home to count. Before running the code, predict what happens when you add 1 mph to both places. Then try 2 mph.

```python
import csv
from pathlib import Path

def extra_hours(shift):
    home = 9 + shift
    away = 8 + shift
    assert home - away == 1
    return 5 * (int(away <= 9) - int(home <= 9))

for shift in (0, 1, 2):
    gain = extra_hours(shift)
    print(shift, gain, "move" if gain >= 5 else "stay")

with Path("research/summary/borrow_changes.csv").open(encoding="utf8") as stream:
    rows = list(csv.DictReader(stream))

def change(omit="none"):
    row, = [r for r in rows if r["sector"] == "all" and r["omit"] == omit
            and r["issue"] == "monday" and r["method"] == "third"
            and r["reference"] == "raw"]
    divisor = 6 * int(row["starts"])
    return tuple(round(int(row[k]) / divisor, 2) for k in ("low6", "high6"))

print("Hours per start", change())
print("Without pair 1", change("pair1"))
print("Without endpoint 2", change("site2"))
```

The two speeds stay 1 mph apart. Only the middle example puts them on opposite sides of 9 mph. In the [real comparison](borrow_wind.md), one unit in a column ending in `6` represents a ten-minute reading. Divide by six to get hours and by all starts to include the times when staying was the decision. Why does leaving out one station change the result more than leaving out one pair? Count how many starts remain in each row.

## 163. When does a move stay ahead?

Try this five-day forecast with noon setup. Each number is the comfortable time if you move minus the time if you stay **on that day alone**. When does the trip first pull ahead? When does it stay ahead?

```python
from pathlib import Path
import csv
from itertools import accumulate

daily = [-4, 5, -1, 1, 1]
running = list(accumulate(daily))
first_gain = next((i for i, hours in enumerate(running, 1) if hours > 0), None)
lasting = None
for day, hours in enumerate(running, 1):
    if hours <= 0:
        lasting = None
    elif lasting is None:
        lasting = day
print(running, first_gain, lasting)

with Path("research/summary/travel_day.csv").open(encoding="utf8") as stream:
    rows = list(csv.DictReader(stream))

def moves(hour, first=0):
    row, = [r for r in rows if r["days"] == "5" and r["kind"] == "move"
            and int(r["setup"]) == hour and int(r["first"]) == first]
    return int(row["behind"]), int(row["comparisons"])

print("Noon", moves(12))
print("3 PM", moves(15))
print("Earliest forecast only", moves(12, 1))
```

The first gain comes on day two. The tie on day three resets the count, so the lasting lead begins on day four. Change the last entry to −1 and see why the final tie matters. Use the [replay](travel_day.md) to compare the number of forecasts that start behind at noon and 3 PM. The two rows follow the same proposed moves.

## 164. When can I check again?

Imagine two incomplete updates just before midnight UTC. One ends exactly on a minute. The other takes one second longer. Predict the displayed times before running this example.

```python
from datetime import datetime, timedelta, timezone

def suggested_retry(finished):
    target = finished + timedelta(minutes=10)
    minute = target.replace(second=0, microsecond=0)
    if minute < target:
        minute += timedelta(minutes=1)
    return minute

first = datetime(2026, 12, 31, 23, 50, tzinfo=timezone.utc)
second = first + timedelta(seconds=1)
for finished in (first, second):
    retry = suggested_retry(finished)
    print(finished.isoformat(), retry.isoformat(), retry - finished)
```

The suggestions are midnight and 12:01 AM on January 1. Dropping the seconds after the second attempt would leave only nine minutes and 59 seconds. The atlas also checks whether the same run will still be available to request. If another run becomes eligible at the suggested minute, it skips the hint.

In the [station results](operations.md#when-to-try-again), why do 23 incomplete responses represent only six runs? Can those records tell you whether a specific campsite will have a complete forecast ten minutes later?

## 165. Can you gain hours and lose points?

Imagine two eight-hour days at the same two camps. Which camp offers more hours at 80+? Which one has the higher average? Try these invented scores for one day at each camp, then check the December results from the project root.

```python
import csv
from statistics import mean

here = [79] * 8
away = [80] * 4 + [50] * 4

def count(scores, cutoff=80):
    return sum(score >= cutoff for score in scores)

for scores in (here, away):
    print(count(scores), mean(scores))

with open("research/summary/hour_counts.csv", encoding="utf8", newline="") as f:
    rows = list(csv.DictReader(f))
five = next(r for r in rows if r["days"] == "5" and r["first"] == "0")
both = int(five["loss75"]) + int(five["loss85"]) - int(five["either"])
print("Fell short at both alternative cutoffs", both)
```

Here, zero hours qualify at the first camp but its average is 79. The second camp has four qualifying hours and averages 65. Change the cutoff to 75. Why does the preferred camp by hours switch even though the averages stay fixed?

The [December study](hour_counts.md) found 16 cases that fell short at 75+ and 16 at 85+. Six appeared in both counts. Set `first` to `"1"` in the row selection to count only the first forecast available for each starting camp and date.

## 166. Can we fit in a three-hour outing?

The list below contains the start hours of comfortable slots on one local date. Before running the code, predict which three-hour starts are still available after noon. A start at 14 means 2 PM to 5 PM.

```python
import csv

def starts(slots, ready, duration):
    available = {h for h in slots if ready <= h < 17}
    return [h for h in sorted(available)
            if all(hour in available for hour in range(h, h + duration))]

slots = [9, 10, 11, 13, 14, 15, 16]
print(starts(slots, 12, 3))

with open("research/summary/outing_days.csv", encoding="utf8", newline="") as f:
    sample = [r for r in csv.DictReader(f)
              if (r["first"], r["days"], r["setup"], r["duration"]) == ("0", "5", "12", "3")]

for r in sample:
    print(r["kind"], r["more"], "of", r["enough"], "gained an outing day")
```

Both 1 PM and 2 PM work. Those starts overlap and count as one qualifying date. Now take 15 out of the list. There are still three comfortable hours after noon. Can you fit the outing in?

In the [December study](outing_days.md), try changing the duration from 3 to 4. The group of 93 alternatives to stays now has more cases where moving adds an outing day. How can this happen? Compare a camp with three consecutive hours each day to one with four. Both qualify for three hours. Only one qualifies for four.

## 167. Can we keep the same start?

Suppose we need three hours outside. The saved forecast offers 9 AM, 1 PM or 2 PM. The update only offers 2 PM. Both forecasts give us one outing day. What does the day count miss?

```python
import csv

saved = {9, 13, 14}
latest = {14}
shared = saved & latest
print("First choice still works?", min(saved) in latest)
print("Shared start hours", sorted(shared))

with open("research/summary/outing_update.csv", encoding="utf8") as f:
    sample = [r for r in csv.DictReader(f) if r["sample"] == "all"]

for r in sample:
    original = int(r["original"])
    common = int(r["kept"]) + int(r["later"])
    assert common == int(r["common"])
    assert original == common + int(r["shift"]) + int(r["lost"])
    print(r["duration"], "hours", common, "of", original, "kept a start")
```

The `&` operator keeps only hours in both sets. Try `latest = {10, 11}`. The intersection is empty, even though an outing still fits. Try `latest = set()` to see the difference between a shift and a loss.

In the [December results](outing_update.md), 87 of 89 three-hour opportunities kept a start. Why is the denominator 89 when 21 drives each covered five dates? Find the dates that never offered an outing in either forecast. Can you also account for all 105 dates in the four-hour row?

## 168. What does agreement buy us?

Two runs of the same model offer the same start. Is that enough reason to expect light wind? Start by comparing two choices on the same 60 station-days. One uses the earliest start in the day-of forecast. The other requires the earlier Monday forecast to allow that time as well.

```python
import csv

with open("research/summary/shared_start.csv", encoding="utf8") as f:
    rows = [r for r in csv.DictReader(f) if r["period"] == "extension"
            and r["station"] == r["issue"] == "all" and r["setup"] == "9"]

def counts(method):
    row, = [r for r in rows if r["method"] == method]
    keys = ("success", "failure", "unknown", "abstained")
    result = [int(row[k]) for k in keys]
    assert sum(result) == int(row["days"])
    return result

latest = counts("latest")
both = counts("both")
print("Day-of only", latest)
print("Both runs", both)
print("Difference", [b - a for a, b in zip(latest, both)])
```

The difference is `[-1, -1, 0, 2]`. Requiring agreement removed one success and one failure. Why would it be misleading to call both withdrawals an improvement? Change the setup from 9 to 12. Compare the fixed start as well. It never abstains. How many extra failures come with its extra successes?

The [study](shared_start.md) also checks which choices changed. If both rules chose the same time and a reading was missing, the unknown outcome has to be the same for both. Counting it as a possible success for just one rule would exaggerate the uncertainty in the difference.

## 169. Why can the net change be a range?

Two possible start times on the same date can share a gap in the station record. If you choose the same time under both rules, its success or failure cancels. Only changes in the chosen time can affect the difference.

```python
import csv

with open("research/summary/shared_margin_choices.csv", encoding="utf8") as f:
    rows = [r for r in csv.DictReader(f)
            if r["period"] == "extension" and r["method"] == "widest"
            and r["issue"] == r["station"] == "all"]

for r in rows:
    changes = [int(r[k]) for k in ("helped", "hurt", "tie", "unresolved")]
    assert sum(changes) == int(r["delayed"])
    known = changes[0] - changes[1]
    low, high = int(r["low"]), int(r["high"])
    print("Ready at", r["setup"], "changed outcomes", changes)
    print("Known net", known, "possible net", low, "to", high)
```

From 9 AM, waiting gained one success and lost four. In the remaining unresolved change, the earlier choice was unknown and the later one passed. If the earlier one would have passed, there was no gain. If it would have failed, waiting helped. That puts the net between −3 and −2.

Change `"widest"` to `"last"` and predict the result before running the code. In the [interactive comparison](margin_view.html), try the same switch from noon. How much waiting does that add? The [report](shared_margin.md) compares actual choices with a separate test of how well the forecasts estimate failure.

## 170. Which mistakes are we willing to make?

Suppose a warning makes us check the wind again before we go outside. We would like to catch bad outings. We would also like to avoid needless checks on good days. The [station comparison](outing_transfer.md) lets us count both using a trial warning threshold of more than 50% predicted risk.

```python
import csv

with open("research/summary/outing_transfer.csv", encoding="utf8") as f:
    totals = {(int(r["setup"]), r["method"]): r for r in csv.DictReader(f)
              if r["group"] == "all"}

ready = 9
for source in ("no_flag", "nearest", "region", "local"):
    row = totals[ready, source]
    false_alarms = int(row["false_flags"])
    misses = int(row["missed"])
    unknowns = int(row["flag_unknown"])
    print(source, "false alarms", false_alarms, "missed", misses,
          "known mistakes", false_alarms + misses, "unknown flags", unknowns)
```

The regional pair raised five false alarms and missed nine failures. The same station’s earlier record raised twelve false alarms and missed two. Both total fourteen known mistakes. Five regional warnings have an unknown outcome. We can’t count those as false alarms.

Change `ready` to `12`. Which source catches the most failures without increasing false alarms over the regional pair? Now try `false_alarms + 2 * misses` in place of the sum. Why can your preferred source change even if every probability stays the same?

## 171. Where did the nearby pairs go?

The [station review](short_pairs.md) has a row for every pair within 50 km. Each test answers a separate question. To count a pair only once when it drops out, apply each test to the remaining rows.

```python
import csv

with open("research/summary/short_pairs_overlap.csv", encoding="utf8") as f:
    pairs = list(csv.DictReader(f))

kept = [r for r in pairs if r["recent"] == "1"]
print("In the January layer", len(kept))
for step in ("recurring", "coverage", "siting", "different_group"):
    before = len(kept)
    kept = [r for r in kept if r[step] == "1"]
    print(step, "removed", before - len(kept), "remaining", len(kept))
```

The sequence is 14 → 9 → 9 → 1 → 0. The first test asks whether the pair supplied enough matching reports in at least 12 of 16 three-day windows. The second tests the two records individually. The last two check coastal siting and geographic separation.

Try starting with `kept = pairs` to include stations outside the January layer. Why does this add more pairs with overlapping hours but leave the final result unchanged? Look for La Paz in the [table](summary/short_pairs_overlap.csv). Compare `windows` with `target_windows`. Two reports can be close together in time while both are early for the forecast.

## 172. Could the nearest terrain point be misleading?

The maritime record for Santa Rosalía lists 3 m elevation. The nearest surface posting is about 37 m. If the pin were slightly off, would a neighboring posting agree within the existing 25 m tolerance?

```python
import csv

with open("research/summary/rosalia_terrain.csv", encoding="utf8") as f:
    rows = [r for r in csv.DictReader(f) if r["location"] == "STA_ROSALIA_SEM"]

for r in rows:
    matched = int(r["within_25m"])
    total = int(r["peninsula"])
    print(r["radius_m"], "m", matched, "of", total,
          f"{matched / total:.1%}" if total else "no land samples")
```

The 500 m circle contains 102 land samples and none matches. At 1,000 m, 32 of 412 match. The larger circle already contains the smaller one. How many matches come from the ring between 500 and 1,000 m? How many new land samples did that ring add?

Try `"verde_page"` instead. The [location review](rosalia.md) explains why finding matching elevations at an alternative position cannot establish where a station measured the wind.

## 173. How many camps gained a wind reference?

A second station helped on 64 checks. There are only 62 camps. How can both numbers be right?

Each pin was checked on 14 dates. A useful station can be available one day and absent the next. Start with the [counts by check](summary/camp_stations_coverage.csv) and then look up the [counts by camp](summary/camp_stations_pins.csv). This runs from the project root using standard Python.

```python
import csv
from pathlib import Path

def read_counts(name):
    path = Path("research/summary") / f"camp_stations_{name}.csv"
    with path.open(encoding="utf8") as f:
        return [r for r in csv.DictReader(f)
                if r["sample"] == "all" and r["elapsed_h"] == "0"
                and r["clock"] == "through_6" and r["radius_km"] == "50"]

row, = read_counts("coverage")
gain = int(row["any_ok"]) - int(row["nearest_ok"])
added, = [r for r in read_counts("pins") if r["metric"] == "added"]
print(gain, "extra checks out of", row["cases"])
print(added["ever"], "camps gained at least once out of", row["camps"])
print(added["half"], "gained on at least half the dates")
```

You should see 64 extra checks across ten camps. Five of those camps gained a reference on at least seven dates. The comma in `row, =` tells Python to require exactly one matching row. If you leave out a filter, you might accidentally mix two different questions.

Change `"50"` to `"10"`. Now the 13 extra checks all came from one camp. That concentration matters if you want to generalize. What would you need to measure on site to tell whether the second station actually describes wind at the van? See the [coverage audit](camp_stations.md).

## 174. Do more matches mean more observations?

Suppose two camps share a station. If both campers can match their meter readings to the same station report, how many times did the station measure the wind?

Compare two schedules on the same set of camp and station pairs. The [meter timing table](summary/meter_camps_matches.csv) includes both camp matches and distinct station-hours. Run this from the repository root.

```python
import csv

with open("research/summary/meter_camps_matches.csv", encoding="utf8") as f:
    rows = {r["rule"]: r for r in csv.DictReader(f)
            if r["radius_km"] == "50" and r["mode"] == "card"}

for field in ("matched", "matched_camps", "matched_station_hours", "by_six"):
    before = int(rows["auto"][field])
    after = int(rows["reference"][field])
    print(field, before, after, "change", after - before)
```

The chosen station's minute added 30 camp matches and two camps. The number of distinct matched station-hours stayed at 186. Only 12 of the extra matches reached the archive within six hours. The `by_six` column measures delivery delay from the planned reading, not the gap between the two measurement times.

Try 10 km. Which differences survive? The [timing study](meter_camps.md) explains why collecting a few well-documented readings at the van would answer a different question.

## 175. What does a net gain hide?

Suppose we wait an hour to take a meter reading. More station matches overall could still mean losing a match at your camp. Compare the two hours for the same plans using [the public counts](summary/meter_start.csv). Run this from the repository root.

```python
import csv

rule = "reference"
with open("research/summary/meter_start.csv", encoding="utf8") as f:
    rows = [r for r in csv.DictReader(f) if r["rule"] == rule]

def total(column):
    return sum(int(r[column]) for r in rows)

lost = total("earlier_only")
gained = total("later_only")
before = total("both") + lost
after = total("both") + gained
assert before + gained + total("neither") == total("paired")
print(before, after, "net change", after - before)
print(lost + gained, "plans changed out of", total("paired"))
```

You should get 353 matches before and 355 after. The net gain is two, but eight plans changed. Three lost a match and five gained one. The 55 plans in the final local hour stay outside the comparison because we did not study the next hour.

Change `"reference"` to `"auto"`. The table now has two rows to sum, one per target minute. What changes and what stays the same? The [late-start study](meter_start.md) explains why a later report cannot recover a missed reading.

## 176. What can change in one minute?

At exactly noon, someone ready to spend time outside can still use the whole noon hour. At 12:01, that hour is underway. How often did losing a slot change whether a drive offered three extra hours? Use the [public replay](summary/home_hours.csv) from the repository root.

```python
import csv

with open("research/summary/home_hours.csv", encoding="utf8") as f:
    rows = {r["local_time"]: r for r in csv.DictReader(f)}

def possible(row):
    return int(row["conditional"]) + int(row["enough"])

before = rows["12:00"]
after = rows["12:01"]
print(possible(before), "could gain three hours at noon")
print(possible(after), "could still do so a minute later")
print(after["fell"], "lost some advantage")
print(after["lost"], "fell below the minimum")
assert possible(before) - int(after["lost"]) + int(after["gained"]) == possible(after)
```

The number with enough potential hours fell from 22 to 21. Eight moves lost some advantage, but only one crossed the minimum. The same 24 moves appear at each time. Four others were already under wind review.

Try `before = rows["12:01"]` and `after = rows["15:00"]`. The number meeting the minimum stayed at 21. Look at `rose` and `fell`. If time passes at both camps, how can moving appear to gain an hour? The [travel-day comparison](home_hours.md) explains what happens when you lose a comfortable hour at the starting camp.

## 177. Which forecast was available at 9 AM?

If a forecast is current at noon, could you have used it at 9 AM? Start with the [December counts](summary/daytime_replay.csv) from the repository root. Pick one search radius so overlapping trips do not count twice.

```python
import csv

radius = "200"
with open("research/summary/daytime_replay.csv", encoding="utf8") as f:
    rows = [r for r in csv.DictReader(f) if r["radius_km"] == radius]

for row in rows:
    available = int(row["available"])
    late = int(row["late"])
    excluded = sum(int(row[key]) for key in
                   ("outside", "expired", "same", "warning", "unavailable"))
    assert available + late + excluded == int(row["moves"])
    print(row["origin_time"], available, "replays,", late, "late forecasts,",
          row["with_hours"], "conflicts in", row["conflict_windows"], "windows")
```

At 200 km you should see 20 replays at noon and four at 3 PM. The number with a forecast that arrived too late for a morning check rose from 11 to 27. Each row describes the same 45 hypothetical drives opened at a different time.

At noon two moves could still gain five hours despite failing the Daytime check. Why does the last column say one window? Change `radius` to `"100"`. The [study](daytime_replay.md) explains how different camps can share a forecast and why adding rows would exaggerate the evidence.
