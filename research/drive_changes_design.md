# Which forecast changed the drive?

**Stage 148 · January 1, 2027 UTC · Exploratory design**

Freeze this comparison before tabulating the reasons. [The hour replay](shared_hours.md) already showed that five of fourteen complete five-day updates fell short despite retaining the required comfortable hours at noon. Earlier work examined [road estimates](road_history.md) under multiple settings. This question concerns the two wind forecasts for a fixed pair of camps.

## Selection

Repeat the [same selection](shared_hours_design.md), including all 33 five-day free moves. Keep tomorrow's original local dates, default preferences, direct distance and noon setup. Only use the very next scheduled issue, received before either local midnight, with matching grid points and no wind warning. Account for every exclusion. Confirm both noon decisions with the actual planner. Count distinct opening issues, ordered drives, starting dates, travel days and consecutive blocks for all complete updates and those that fail. Overlapping proposals do not constitute independent tests.

## Tests

- Recompute both forecasts from hourly inputs in Python. Check each complete update against the saved drive review, including all failed tests, both camps' scores and the displayed daily comparisons when available. Report every missed rule, counting cases once per rule. Separate a deficit against the basic 15 Daytime points from a deficit due to the distance increment. Remove only the distance charge as a sensitivity check.
- Change one camp's forecast at a time, keeping the other at its original values. Reapply **all** requirements including net hours after setup. For failed updates, count those that fail with just the starting camp changed, just the destination changed, either alone or only with both. Count passes where either single change would have failed. Compare the signs of the two changes in average Daytime comfort. These artificial combinations diagnose sensitivity, never stand in for a weather forecast or identify causes.
- Before seeing the next update, could a traveler have noticed a vulnerability? Compare the existing previous-issue check at noon with a simple count of just three qualifying days out of five in the opening forecast, the minimum for consistency. Require a match on the same dates and camps for the earlier comparison. Keep missing previous runs separate. For each indicator count both later misses detected and still-qualifying moves flagged, alongside the default of flagging none. Report overlap in availability. No fitted thresholds or policy changes.

Use the verified December calendar, never skip a missing issue and never read held observations. Release only aggregate results. Report forecast disagreement, not skill, real camping outcomes or safety.
