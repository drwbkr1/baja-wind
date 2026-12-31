# How timing a report can change the comparison

Stage 126 · Retrospective sensitivity analysis, specified before tabulating
the new scenarios. We already know the [autumn results](airport_turns.md).
No new fit, validation set, travel logs, winter observations or policy tuning.

Use the unchanged Stage 123 airport replay. Verify the original seven IFS
issues, archive receipts, holds, clocks, and predictions. Evaluate only
the three November windows. Each has five local days and eight targets
per day from 09 through 16. Keep the original airport speed within 20
minutes of each target. Retain missing slots. For comparisons between
airports require the original five-minute maximum separation as well.

## Selection among usable hours

Use all available reports as reference. Contrast three illustrative rules
for recording a usable report. A calm trigger favors measured speeds at or
below 9 mph. A windy trigger favors those above 9 mph. A forecast trigger
favors raw IFS speed above 9 mph, whether or not it was correct. Assign
probability 0.8 to favored hours and 0.2 otherwise. Also show a uniform
0.5 rule. Use ratios of expected totals, equivalent to repeating this
calendar many times. These are neither individual random diaries nor
expected ratios for a single short trip. Make no estimate of real response
rates or of wind during missing hours.

1. Count each available airport hour once. Compare mean measured speed,
   signed error (prediction minus report) and mean absolute error in mph.
   Include raw IFS, the October site offset, site by hour average, and
   the two models transferred from the other region.
2. Use the four original pairs with home fixed by October. For each
   pair and week let only the home condition trigger a report. Assume
   access to a simultaneous comparison at the other airport when matched.
   Calculate the change in fraction at or below 9 mph, destination minus
   home, scaled to 40 hours. Average these rates equally across the 12
   windows. Count crossings in each direction against the reference
   rate of at least 5 per 40. Preserve the separate full-calendar
   bounds from Stage 123. A rate crossing cannot authorize a move.

## One planned appointment each day

For each pair and week, choose one of eight local hours independently
and uniformly per day before seeing the wind. Enumerate all 8^5 schedules.
A missed match stays missing, with no replacement. Tabulate the number
of matches and counts above or below the same rate cutoff by reference
class. Keep empty schedules separate. Report the fraction disagreeing
with the available-hour classification among nonempty schedules and
show how often all five appointments match. Compare with the same
time each day for all eight fixed times separately as a group.

The comparisons share airports and weather. Count schedules as hypothetical
choices, never as additional independent trips. Keep only aggregate results
public. Do not infer comfort, actual field behavior or travel benefit from
an airport wind threshold.
