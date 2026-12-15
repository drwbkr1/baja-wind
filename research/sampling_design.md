# Does one reading represent an hour for a three-day choice?

## Scope before computing the new comparisons

Use the [autumn transfer experiment](exposure.md) again. Prior mean-speed results, missing nominal hours, the sensitivity to Cabo Pulmo and station clock layouts are known. Fix the following analysis before calculating within-hour speed counts. This is retrospective development work. Keep the [prospective winter benchmark](protocol.md), other stations and atlas rules separate.

At the atlas defaults, sustained wind above **9 mph** alone costs more than 20 points. Passing the speed screen is necessary for a score of at least 80. A gust can still push the score lower. Compare speed counts only. Avoid inferring the duration of an individual report or the time period over which gusts were measured.

## Freeze the choices

- Verify the six original SIVEA stations, location holds, six distinct forecast points, original pilot receipts, and the saved transfer study. Use its November 9, 16 and 23, 2026 Monday 00 UTC land IFS runs. Use all four fixed within-region pairs up to 200 km, days 1–3 and 4–6, counting Monday as day 1. Each comparison has 24 targets at 16 through 23 UTC. This common clock can differ from local camping hours. Do not assume the first forecast was available at initialization.
- Keep the frozen hourly predictions for raw IFS, local additive correction, local mean speed by UTC hour and the two cross-region ridge fits with direction alone and with geography added. Count each prediction at or below 9 mph. Add a local baseline that sums the fraction passing at each station and UTC hour in the four training weeks starting October 5, 12, 19 and 26. Use only nominal reports matched to valid forecasts, at least 20 per hour. Skip November 2. Never change a prediction in response to test coverage. Require all forecasts for every comparison.
- Compare the first station's total minus the second's. Positive means more qualifying hours at the first. Predict a direction only when one forecast leads by **at least three** hours over three days, the scale of the atlas hours condition. This isolates one condition before setup costs. It cannot decide an actual move. Also track simple ranking with ties. Use exact counts and fractions.

## Change only the reference

1. Use the same observation as the pilot at minute zero. Compare with the fraction of six reports passing at offsets 0, 10, 20, 30, 40 and 50 minutes. Interpret 4/6 as two thirds of one equivalent hour. Check how often a nominal pass includes a later failure and vice versa, across unique station hours in the paired panel.
2. Read speeds by header in km/h and convert using 1.609344 km/h per mph. Accept seconds within the scheduled UTC minute. Exclude missing, repeated, nonnumeric and out-of-range (outside 0–150 km/h) slots. Confirm the minute-zero values and missingness against the pilot. Never replace an absent report.
3. Primary analysis requires all 24 simultaneous complete hours at both stations. Count attrition from all 24 pair windows. Repeat at six or more complete simultaneous hours on each day, using those same hours for both references and scaling each day's mean to eight hours. The forecast always uses all 24 targets.
4. Test timing ambiguity by also using offsets −50 through 0 every ten minutes. Compare all three references only on the intersection of both complete six-report sets, requiring all 24 hours. Do not choose an interval based on agreement.
5. Report the full panel and each region. Repeat without Cabo Pulmo using the corresponding frozen refits and remaining pairs. These are dependent checks with shared stations, forecasts and weather. No independent-trial intervals or selection of a model, threshold or clock from these scores.

## Outcomes

The primary question is how often the observed three-hour direction changes, distinguishing gains, losses and reversals of a qualifying lead. Also report strict rank reversals, transitions through ties and the mean absolute change in the signed gap.

For each fixed forecast and reference, report mean absolute gap error, ranking outcomes including ties, how often it signals a three-hour lead, how often that lead is confirmed in the same direction, how often it favors the worse station, and how often it misses a qualifying direction. A reversed three-hour call also misses the true direction. Count zero denominators explicitly. Keep per-window evidence private. Publish original aggregates only.
