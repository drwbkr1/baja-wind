# Can a neighboring station stand in for the place we want to visit?

**Stage 170 · January 1, 2027 UTC · Exploratory design**

The [timing analysis](shared_margin.md) found lower pooled error for the local failure rate than the rate from the opposite end of Baja. We know the station totals, the advantage at noon, the morning concentration of misses at Todos Santos and the [earlier transfer results for drives](borrow_wind.md). No new sites or outcome weeks enter this analysis. Specify this comparison before measuring the new predictions. This is a test of a method on familiar autumn data.

## What stays fixed

Reuse the hash-checked inputs, eligibility, local clocks, three-hour outings and observed event from the [previous design](shared_margin_design.md). Use the **first shared start** under the 9 AM setup, with noon as a separate comparison. Keep the station, dates and choices fixed for every method. No travel or rescheduling. Use Tuesday through Saturday from the November 9, 16 and 23 Monday issues to estimate rates. Use only the November 30 and December 7 issues to evaluate them. The same three hours must pass in both the Monday and day-of forecasts. A single sustained speed report above 9 mph in 18 scheduled ten-minute reports establishes a failure. With no exceedance, gaps leave the outing unresolved. Keep unoffered dates separate. Do not use winter readings, private trips, campsite records or new downloads.

## How to borrow a record

Hold out the target station completely from all transfer fits. Train separately by setup on resolved earlier offers, adding one success and one failure per fitted rate. Pool rows before smoothing. Use only the data an instrumented location could supply, with each method evaluated on the identical later offers.

- **Regional reference.** Pool the two other stations in the same sector. These are the northern or southern groups used in the earlier work.
- **Nearest.** Take the closest of those two by great-circle distance from the frozen catalog. Check that it is also the closest of all five other stations. This is the primary comparison. Show all six distances and count how often the sole provider is more than 200 km away. The closest pair is already known to be about 77 km apart. This sample cannot measure transfer at shorter distances.
- **Farther.** Use the other station in the sector as a distance control. Also reproduce the published all-five, opposite-sector and target-only rates. Only the last of those methods may use observations from the target station.
- **Clock.** For regional, nearest and local rates, estimate a second rate at the exact local starting hour. Add five equivalent offers at the corresponding overall rate. If there are no matching starts, keep the overall rate and count the fallback. Compare the local clock model directly to the regional clock model as well as the regional baseline.
- **Upwind exposure.** For each offer, take the target's three day-of wind directions and the frozen 16-direction profiles. Compare the target and each of the two regional candidates at those same three bearings. Use the mean absolute difference in sampled ocean fraction out to 10 km and the mean absolute difference in terrain horizon through 5 km. Scale each difference by that feature's range across all 32 directional values of the two candidates. Ignore a constant feature. Sum the two scaled distances and borrow the rate from the closer profile. Break ties by geographic distance and then station code. Repeat at bearings rotated 180 degrees as a negative control. Match geography only. The borrowed rate uses all earlier eligible winds, without filtering by direction. Never optimize bearings or weights on the outcomes.

Check profile and station identities, forecast cells, issue times, timestamps and speed and direction units. Freeze the source choices and estimates before joining later readings. Reproduce the previous pooled and individual results before reporting any gains.

## How to judge the results

Report Brier scores for the failure probabilities on resolved outings, lower being better. For differences from the regional reference, also bound average error changes over all offers by assigning the same unknown result to both methods. Separately compare matching clock models and upwind versus reversed bearings. Report individual weeks and stations, and omit each station as a scoring target in turn while keeping fits and source roles fixed. Distinguish these summaries from testing at a completely new station.

As a decision check, mark a choice for review when its estimated probability of failure is strictly over one half. Count review flags, known failures caught, good outings flagged, known failures missed and flagged unknowns. Include a no-flag reference. This diagnostic gives equal weight to the two known mistakes. Do not treat it as a camping threshold, change a forecast, or cancel an outing. Report where geographic selection actually changed the source. No post hoc tuning, independence assumption or live corrections.
