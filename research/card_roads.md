# Would a different camp justify the drive?

**Stage 144 · January 1, 2027 UTC · Exploratory decision audit**

A five-day wind pick in the December 31 outlook was 89 km away in a straight line. The gain justified up to 101 km one way. The shortest of the four map estimates was 112 km. Entering that estimate in the planner favored staying. A traveler with a better route can still check it. [Read the road warning](operations.md#check-the-road-distance).

## How often did the roads change the picture?

In the five-day replay, 33 of 640 searches produced a possible move. **Three exceeded the wind limit in all four map tests. All three were the same drive.** They appeared on December 30 at 00 UTC and December 31 at 00 and 12 UTC. Four other proposals depended on the map assumptions.

| Full days | Move previews | Distinct drives | All four fit | Mixed | All four over | Incomplete |
|---|---:|---:|---:|---:|---:|---:|
| 5 | 33 | 9 | 25 | 4 | 3 | 1 |
| 2 | 48 | 19 | 26 | 0 | 1 | 21 |
| 7 | 37 | 9 | 19 | 5 | 8 | 5 |

Each row uses the same 20 available issues and the same 32 starting camps. The destinations change with duration. The short stays selected a broader set of routes with more gaps. A difference between rows cannot establish a causal effect of stay length. Even four matching estimates leave surface, access, travel time and the exact entrance unverified.

## What did the other cards offer?

Seven five-day searches had at least two wind-qualified drives. Each had four estimates for the first drive and for at least one alternative. Three of those seven leaders went over the limit when unpaved rural roads were restricted to the vicinity of the camps. This happened at both radii. **In those three comparisons, no fully measured alternative passed under the same restriction.** At the more permissive setting all seven leaders fit.

None of the three five-day leaders over the limit in every test had another wind-qualified option. That leaves no opportunity to test a substitute in those three searches. The seven-day replay had one comparable case with all four tests over. Its other drive also exceeded all four limits. In the two-day replay all ten leaders with a fully measured comparison fit every test. A zero count with no opportunity tells us little about whether another drive could help.

The [whole-map cards](pick_fit.md) showed three wind-qualified alternatives across the five-day searches. Two exceeded the wind limit on all four estimates and one had mixed results. Narrowing the map to nearby free camps showed six alternatives. Three exceeded all four limits, one had mixed results, one fit all four and one had incomplete data. The atlas checks each visible alternative against its own road and wind gain, even on a shared forecast point. It never silently chooses a replacement.

## How to reproduce the comparison

The [design](card_roads_design.md) uses 20 archived forecasts from 29 consecutive twelve-hour starts, December 17–31, 2026. Nine missing issues remain blank. Each stay starts tomorrow according to the original receipt and uses full matching local dates. The preview considers free camps within 100 km direct, either direction, either coast, default comfort and no delay. Daytime sorting determines the cards. Views differ only in geographic and fee filters.

The [national road tests](road_gaps.md) use two search radii around each pin (1 and 3 km) and two surface assumptions. The broad test permits unpaved rural roads throughout. The local test restricts them to within 15 km of the camps. Each estimate includes both straight connections to the mapped roads. All four use the same network. They are sensitivity checks on the same trip.

[Python](card_roads.py) reconstructs the wind scores, destinations, order and matching dates. It enumerates whole-kilometre entries that keep the Daytime gain at or above 15 points plus 0.05 per km, using at least the direct distance. In these direction-neutral comparisons there is no backtracking penalty. Metres including the approaches round up to whole km and equality passes. The [app replay](check_card_roads.js) selects each qualifying destination in turn, tests each available estimate as a manual entry and checks the limit, the next kilometre and a blocked road. The two implementations matched on all 1,920 starts. This exercise uses forecast and map inputs only. It excludes held outcomes, personal plans and check-ins.

- [Totals](summary/card_roads.csv) count starts by the leading drive (`lead_`) and additional visible qualified cards (`card_`). `multiple` requires another passing drive. `comparable` requires all four distances for the leader and at least one alternative. `rescue` counts starts where a fully measured alternative fits a setting the leader fails. `strict` requires one alternative to fit all four while the leader fails all four. No direct pass lacked an admissible whole-km entry.
- [Matched road assumptions](summary/card_roads_tests.csv) count each search once within a setting. Use `lead_over` as the denominator for a change of destination. `other_fits` counts any measured alternative that fits, `visible` requires its exact card and `shared` requires an alternative sharing the leader's forecast point. The same forecast, trips and assumptions recur across rows. Keep them separate.
- [Five-day results by issue](summary/card_roads_issues.csv) retain the missing starts. Distinct route counts do not add across dates. The [Python exercise](learning.md#144-would-another-drive-fit) and synthetic tests use the public counts. The full replay needs the original private weather responses and December road profile. It reads only the fixed profile from the weekly study. The browser check requires a built atlas with those roads, Playwright Core and Chromium.

```sh
python -S -m unittest discover -s research -p test_card_roads.py
node --test research/test_pick_fit.js
python -S research/card_roads.py --verify
node research/check_card_roads.js
```

The [earlier road study](road_choices.md) lacked a comparable second connection under its screened network. It used different dates, sites, stay lengths and road data. The new coverage supports a paired map comparison. Actual benefit from driving still requires route and setup observations alongside comparable winds at both camps.
