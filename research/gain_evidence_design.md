# When two forecasts favor the same hour, does the wind agree?

Stage 128 · 31 December 2026 · Exploratory, after seeing the earlier
[drive outcomes](drive_update.md) and [campsite forecast overlap](gain_hours.md).
Write these rules before computing the agreement groups against minute reports.

Use the unchanged [Monday and Tuesday forecasts](drive_update_design.md)
for the five historical weeks starting November 9 through December 7.
Recheck source receipts, October fits, forecast points, local clocks,
predictions and decisions. Keep the late December 14 pair out. No personal
records, reserved station, winter outcomes, new model fit or planner change.

## Primary comparison

Fix the original Monday raw IFS moves among four pairs in both directions.
Keep the same origin, destination and five local days. Ignore the first
three hours spent traveling. Compare the remaining 37 hours from Tuesday
noon through Saturday afternoon in the original 9 AM to 5 PM window.
A forecast favors moving for an hour only when the destination speed is
at most 9 mph and the origin speed is above 9 mph. Classify each hour as
both issues, Monday only, Tuesday only or neither. Freeze these labels
before reading the minute reports.

The primary contrast is both versus Monday only. What fraction of matching
ten-minute report pairs show a calm destination and a windy origin at the
same scheduled UTC minute? Count the reverse, both calm and both windy
separately. Also report the destination calm rate regardless of the origin,
and the mean difference in calm indicators. Compare both with Tuesday only
to ask whether the earlier forecast adds information to today's call.
Use six scheduled minutes per hour from :00 through :50, requiring a valid
unique reading at each end as in the original pilot. Bound the fraction of
true gains across all scheduled slots using the information from either
endpoint when the other is missing. Do not turn unmatched minutes into ties.

## Checks on the interpretation

- Repeat across all 40 directed starts, keeping that analysis separate.
  For the original moves compare hours near the cutoff with the rest.
  Use a fixed band within 1 mph inclusive at either end of the Monday
  forecast. Separately exclude observed pairs within that band at either
  end. Report counts so sparse or empty groups remain visible.
- For each primary contrast, compare only drives with matched minutes in
  both groups and give each such drive equal weight. Repeat the pooled
  calculation leaving out each station involved and each week in turn.
  Do not treat the reverse direction, nearby minutes, shared stations or
  overlapping groups as independent. No significance or calibration claims.
- On the same matched minutes, compare nine frozen predictors from the
  [October study](local_hours.md), including hourly references and the
  transferred terrain and ocean model. Forecast the signed advantage by
  subtracting the two marginal probabilities of calm. Score squared error
  against the observed signed indicator, separately on Monday and Tuesday.
  A difference of probabilities is an expected net advantage. It is not the
  probability of a unique gain. Repeat for models omitting Cabo Pulmo as a
  donor. Do not optimize thresholds or choose models on these results.

These are retrospective station comparisons of wind speed, with no
evidence of timely delivery, actual campsite gusts, observed comfort,
driver behavior or sensor independence from IFS. Publish grouped results
only. Preserve the distinction between forecast agreement and observations.
