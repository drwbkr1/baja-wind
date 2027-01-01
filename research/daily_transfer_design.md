# Can a correction learned elsewhere pick the calmer station?

**Stage 150 · January 1, 2027 UTC · Exploratory design**

The [daily replay](daily_order.md) found 58 correct Tuesday choices out of 96 for raw IFS and 72 with corrections learned at those same instruments. The [three-day transfer test](exposure.md) was sensitive to a single training station. Fix these comparisons before fitting any new models. We know this panel's outcomes. This extends development work, with no claim of independent validation at new sites.

## Split and clocks

- Keep the five original weeks starting November 9 through December 7, 2026, four unordered pairs and 25 Tuesday through Saturday dates in [the daily design](daily_order_design.md). Check the six distinct IFS cells, sensor locations, source receipts, UTC clocks, conversions, direction and 16-sector geometry. Use the full eight forecast hours from 9 AM to 5 PM at each station. Tuesday 00 UTC is primary. Repeat for Monday 00 UTC at the same valid hours. The runs are dependent.
- Train only on the October 5, 12, 19 and 26 Monday 00 UTC runs. Omit the November 2 week. For Tuesday forecasts train on local days 0–4 from issuance, for Monday use days 1–5. These are day offsets from the UTC initialization date. Use local hours, accounting for the one-hour change in northern UTC offset. October supplies no separate Tuesday initialization. Train on an hourly mean only with six valid scheduled ten-minute wind speeds. Keep zeros. Exclude duplicate minutes and invalid values. Require at least ten complete examples per station at each local hour and two or more donors per fit.
- Use all three northern stations for predictions in the south and all three southern stations for the north. Repeat each fit omitting each donor in turn while keeping every evaluation case. No instrument or observation from the target region enters training, standardization or prediction for that region. No target history, station ID, measured direction or observed weather from the evaluation period enters a model. Retain the previous fixed October preference and local correction solely as known-station references. Check the original historical forecast and observation summaries. Freeze all predictions before matching them to the daily outcomes. No winter data, check-ins, reserved stations, later receipts or tuning.

## Fixed models

Predict observed minus raw sustained speed in mph. Use the [earlier ridge specification](exposure.md#fixed-comparisons) with an intercept, population standardization on donor rows, zero weight on constant predictors and a fixed 0.1 penalty on standardized slopes. Clamp corrected speeds to zero before averaging. Use the same hours across methods.

1. Raw IFS, then a constant mean error from the donor hours.
2. Speed alone, then speed plus day offset and eight local hour indicators.
3. Add eastward and northward wind components from the forecast.
4. To the directional fit add the wind-scaled horizon anomaly only, ocean fraction anomaly only or both. The combined model against direction alone is the primary comparison. As a negative control, select both geographic features from the opposite bearing, holding the forecast vector fixed. Reuse the [archived terrain and coast definitions](exposure.md#predictors). No new extraction or model choice based on results.

## Measures and stress tests

- For each daily pair average all eight predictions per station. Use the [same observation rules](daily_order_design.md#observation-and-reference-rules), ties and measures of correct choice, large errors, gap error and excess wind. Compare the corrected choices on identical days. Report gains and losses against raw and directional choices. Count cases detecting a reversal of the fixed October order, separately from mistaken departures from that order. This uses October preference for evaluation only. Report by sector, pair, week and agreement of the two raw forecasts. Repeat overall with all 48 paired reports and with the first minute of each hour.
- Separately measure hourly mean absolute error and bias at the six stations on complete hours, counting each station and valid time once. These hours include a station with no nearby partner.
- Check each wind-scaled geographic feature against the training range before observing outcomes. Report affected hours at all six stations. Split the daily comparisons by whether **any** of the 16 station-hours is outside either upwind geographic range. Also count hours outside any predictor range. These are marginal limits. Passing them cannot establish support for a combination.
- With each donor removed, count changes from the three-donor choice, correct choices and excess wind in the unchanged target region. For direction, combined and reversed models, separate days with the same nonzero sign in all four fits from other days. Report both coverage and errors. Unanimity can preserve a shared mistake.
- Compare the two forecast starts without pooling them. Count station pairs once per date. Four overlapping pairs, five reused weeks and two regions do not support independent-trial intervals or a deployment claim. A lower hourly error alone is insufficient. Keep raw IFS in the atlas. Publish only aggregates, methods, a figure and a Python exercise.
