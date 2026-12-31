# Does a forecast update change which drives fit?

Stage 138 · Exploratory forecast comparison · 31 December 2026 UTC

The [surface study](road_sensitivity.md), [hour replay](gain_hours.md)
and follow-up availability are known. The next issue is missing for
three of the 19 mixed proposals. Fix this analysis before calculating
new road limits or joining changes in road fit to the wind examples.

## Cohort and timing

Retain the 181 original five-day proposals from the [December
calendar](gain_hours_design.md). Match on issue, direction of travel
from one pin to the other, search filter and departure delay. Verify
the two forecast points, the receipt timestamps and the same five
local dates. Check only the next scheduled 12-hour issue. Never
substitute another camp, weather point or later forecast.

Keep the original follow-up categories in order. Set aside missing
and late receipts, changed points, and any wind review. Keep updates
on or after the first date at either endpoint as remaining-hours
comparisons only. A full comparison requires both camps to have five
complete dates still ahead at receipt. No wind limit from a partial
day. Use 9 AM setup, default preferences, no entered road distance,
either direction and no backtracking charge.

## Which road tests change?

Start with the **19 proposals with a mix of road results**. Of those
with full follow-up, how many still qualify at direct distance and
retain at least one map estimate inside the new limit? Hold the four
road estimates fixed at both times. Count fit at equality and use
unrounded distances including both approaches. Separate direct failure,
no whole entry, incomplete road data, all over, mixed and all within.
Check which of the four tests changed. Show each opening group and all
181 proposals for context. Report distinct issue, ordered pair and delay
combinations across filters, plus routes and issues. Never sum routes or
issues across categories.

## Is the wind example useful as a prediction?

On the same full follow-ups with at least one original fit and four
measured estimates, compare two simple predictions. Persistence expects
a fit again. The alternative expects a fit only if one survives the
previously defined 1 mph change at each camp. Require passing the
direct wind and setup tests as well. Count retained fits, lost fits,
correct and incorrect warnings, and total disagreements with the next
issue. Give the same results after collapsing duplicate filter hits.
Check consistency within each duplicate group before collapsing.
Keep unresolved next or example results separate.

Verify with the actual saved-plan logic in JavaScript, independent
Python scoring and the stored inputs to each previous comparison.
Use only archived forecasts, map data and synthetic tests. These
forecast changes are neither measured forecast errors nor observed
outcomes. There is no evidence here to modify scoring, issue automatic
warnings or replace saved decisions. Keep private records local and
winter evaluation outcomes unopened.
