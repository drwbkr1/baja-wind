# When do a later setup and different wind matter together?

Stage 130 · 31 December 2026 UTC · Exploratory follow-up to the
[bearing study](bearing_control.md), [wind sensitivity check](split_wind.md)
and [atlas update comparison](gain_hours.md). The original forecasts
and many outcomes have been studied. Record these rules before
computing the new combinations.

## Fixed drive

Keep the origin, destination, forecast issue, days and distance fixed.
Use the original forecast and each of three examples. Make it 2 mph
calmer at the origin, 2 mph windier at the destination, or 1 mph
calmer here and 1 mph windier there. Floor at zero. First compare
noon with 3 PM setup on the first day. Also check a one-hour delay
from noon and a change from 9 AM to noon. Keep the remaining four days
unchanged. Use local whole hours, 9 AM through 4 PM. A 5 PM setup
retains none of that day's hours.

Count a combined failure when the original passes for both setups and
the example passes for the earlier setup but fails for the later one.
Show other failures too. Separate examples may flag the same move.
Do not add their counts. Report how many examples have an exact last
setup hour before 5 PM and how many fail whatever the setup. Recompute
all nine setup choices before checking the displayed cutoff.

## Historical observations

Use the original October snapshot for provenance and the [five-week
drive panel](drive_update.md) for evaluation. Keep all 40 starts for
each of Monday and Tuesday, and raw IFS speeds only. Use the same
forecast across setups. At most 9 mph earns one hour. A move needs
at least five extra hours after travel. Match the original noon calls.
Select all decisions before joining scheduled ten-minute reports.
Recheck the original issue, grid, clock, units, observation counts and
frozen predictions. Exclude the late December 14 pair, reserved sites
and all winter evaluation outcomes.

For the combined failures only, what if we stayed instead? Compare
with following the original forecast at the later setup. Count definite
losses, gains of at least five equivalent calm hours, and uncertain cases
separately. One equivalent hour is six qualifying reports. Include
all available origin hours and only post-setup destination hours.
For a shared missing report apply its net signed weight before
assigning either extreme. Report the difference per 40 starts.
These bounds describe missing reports only. This is a diagnostic,
never a new rule.

## Atlas forecasts

Reuse the [frozen campsite sample](gain_hours_design.md), first
issue of each scheduled comparison, opening calls only, with the
same filters, receipts, five-day windows and immediate or second-day
departure. Keep drives even if there was no later update. Use both
wind and gusts shifted by the same amount and all operational tests.
Compare actual planner output with a separate calculation from the
original km/h arrays. Count distinct ordered routes and initializations
alongside repeated proposals. Do not treat these simulations as
observed camping outcomes or pool them with the station study.

No new collection, user decisions, personal pins, parameter search,
probability claims or deployment of forecast adjustments. Publish only
aggregated results. Leave saved plans and their review rules intact.
