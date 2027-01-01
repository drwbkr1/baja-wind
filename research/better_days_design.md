# Does requiring better wind on most days improve a drive?

**Stage 159 · January 1, 2027 UTC · Exploratory design**

We know the [campsite duration patterns](short_stay.md), the [five-day station gains](gain_size.md) and the [updated forecasts](drive_update.md). Fix the analysis before retrieving extra gust forecasts, counting trips or joining observations. These are familiar development weeks. A new analysis of them cannot serve as an independent test of a rule chosen with those results in mind.

## Inputs

Use the same six station points, four pairs within 200 km in both directions and five Tuesdays from November 10 through December 8, 2026. Both directions represent separate hypothetical starts. Hold the two places and weather dates fixed. **Four days using Monday 00 UTC IFS** is primary, since only a strict majority excludes a two-two split. Also report two, three and five days. Repeat from the Tuesday 00 UTC issue on those same local dates. Treat historical retrievals as available for analysis only. No claims about operational availability. Preserve the December 14 exclusion, Ensenada, winter evaluation and personal records.

Use the gusts from three original pilot Mondays. Request the remaining two Mondays and five Tuesdays from [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api) at the original public station coordinates, with all three fields. Keep the exact initialization, UTC clock, 168 leads, land grid, units and original station order for each file. Store raw files, request, retrieval time and digest locally. Require the same returned cells and identical sustained speeds and directions to the earlier study. Reject missing gusts on any required hour. Never substitute an adjacent issue, invent gusts or use observed wind for a prediction. Report an incomplete panel separately if needed.

## Decisions before outcomes

Run each trip in isolation, assuming camp eligibility at both station points, either direction, straight-line distance and noon setup. Use default unrounded hourly wind and gust scores, Daytime and General scores, dates and tests. Check the Python reconstruction against the atlas JavaScript on each trip. Count 9 AM through 4 PM local slots at 80 or higher. Remove the first three destination hours only when counting usable time. Count a better day when the full Daytime score improves by at least 10 points. Use all calendar dates including the travel day.

1. Compare the full planner with the same tests **without** the majority requirement. Count all rejected trips, including how many would pass if exactly half the days improved. Separately count four-day vetoes after a three-day pass. Show if other constraints would independently rule out a move.
2. Isolate the majority test in a simpler decision. Require at least as many extra comfortable hours as dates, with and without the majority test. Compare with allowing a tie, requiring a mean improvement of ten Daytime points instead, and taking the largest forecast gains at the same move count as the strict test in each week and sector. Break ties by shorter direct distance, then fixed origin and destination identifiers. Keep all choices fixed before looking at reports.
3. Compare with staying everywhere and the [nine October models and baselines](local_hours_design.md) at the same minimum gain in predicted equivalent hours at or below 9 mph. Retain the earlier tolerance of 1e-10 hour. These methods target sustained speed. They cannot reconstruct the planner's gust or overnight checks. Verify the original five-day results.

## What counts as evidence

Use the original six scheduled readings per hour. Each report at or below 9 mph contributes one sixth of an equivalent hour. Measure the gain against staying on the same dates after setup. Require at least one equivalent hour per day on average for a hit. Report clear hits, shortfalls, unresolved decisions, clear losses and missed clear hits. Compute mean benefit across **all** starts with staying worth zero. Also subtract an illustrative five hours per move. Compare policies on the same starts, combining signed weights on each shared station time before bounding missing values. Check the net value of each veto directly. These are missing-data bounds, not intervals for future performance.

Report results by sector and combined. For the primary comparison repeat after dropping one week and one unordered pair at a time. Keep repeated directions, common measurements, overlapping stay lengths and repeated forecast dates explicit. Counts cannot validate gusts, nights, road conditions, beach exposure, independence of station reports from IFS assimilation or comfort at a van. Do not tune rules, change saved recommendations or use winter labels. Publish only aggregate tables and a reproducible figure.
