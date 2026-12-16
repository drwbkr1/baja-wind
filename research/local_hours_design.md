# Can a correction learned elsewhere predict usable hours after travel?

**December 16, 2026 UTC · Retrospective development study.** Record the design before requesting the November 30 and December 7 runs or estimating these models. We know the [October and November pilot](sampling.md), including the weak transfer results, local time patterns and Cabo Pulmo sensitivity. The historical station files were collected earlier and may have been seen during quality checks. This is neither an independent registration nor the [prospective winter test](protocol.md). Keep the winter dates, the reserved Ensenada location and all personal data out of the experiment.

## Panel and clocks

- Use the existing six SIVEA stations, four directed-as-both-ways pairs within 200 km, two geographic sectors and verified land cells from the [exposure study](exposure.md). Honor active identity holds. Use the original immutable pilot reports. Add just two historical IFS 00 UTC runs via Open-Meteo at the six public stations, retaining request, receipt, bytes and digest privately. Reject changed cells, units, leads, missing fields or mismatched receipts. Never backdate retrieval.
- Fit exclusively on four Monday issues from October 5 through 26, 2026. Exclude November 2. Show November 9, 16 and 23 as a familiar development period. The **primary extension** is November 30 and December 7, separately and together. Never refit or tune on either evaluation period. Preserve any unavailable issue explicitly. No fallback to a different date.
- Use the next five complete local dates Tuesday through Saturday, 9 AM to 5 PM excluding 5 PM. Use the atlas clocks for BC and BCS. Verify local labels at both ends, including the northern clock change between October and November. Use the issue's 10 m forecast speed and meteorological direction only, in mph and degrees. Never use measured direction as a predictor.
- Count scheduled minutes 00, 10, 20, 30, 40 and 50 in each target hour. Exclude duplicates and absent or invalid samples. The target is the fraction of six readings at or below 9 mph. Fit and evaluate hourly predictions only with all six. Each training station must have at least ten complete examples for each local hour. Six passing reports count as one equivalent hour. This does not establish elapsed calm time. Omit gusts, sleep, access and subjective comfort. These observations do not measure conditions at a van.

## Models and scoring

Train only in the opposite region for each target sector. Use the same rows and a fixed ridge penalty of 0.01 times half the squared standardized slope norm added to **mean** binary cross entropy, unpenalized intercept. Drop constant predictors and learn means and scales only from fitting rows. Fit directly to the six-report fraction. The primary comparison adds upwind geography to the direction model. Fit every model before inspecting evaluation scores.

1. Raw IFS threshold and the training region's historical pass rate by local hour.
2. Logistic regression on speed alone, then speed plus departure-relative day number and local hour indicators, then add forecast east and north components.
3. Add the [frozen geography](exposure.md) predictors, horizon and ocean anomalies scaled by speed. Reverse their bearings by 180 degrees as a diagnostic with the wind components unchanged.
4. As known-station benchmarks only, use that station's October pass rate by hour and a fixed local speed offset based on the mean of the six readings minus forecast, then threshold. No station indicator, local history, neighbor reading or target-period observation enters a transfer fit.
5. Refit without Cabo Pulmo as a **donor only**, preserving all northern targets. Show this separately. The southern predictions must remain identical.

Compare mean squared probability error per individual reading (Brier score), averaging complete station hours once. Include forecast and observed fractions. Report both sectors and individual weeks. For the clock audit, also score the same fitted models on the seven daylight slots shared with the old 16–23 UTC window and on the added final hour in the north. No shift of a forecast onto a different valid time.

## Travel screen

For each ordered pair of stations and each issue, sum predicted probabilities at the destination after setup minus those for staying all five days. Primary setup is noon in destination time on the first date, with 9 AM and 3 PM sensitivities. A gain of at least five equivalent hours is a positive call. This isolates just the hours test. It cannot reproduce the full relocation decision. Include stay-everywhere and switch-everywhere baselines. Keep both origins, including reverse trips, in the denominator.

For observed gain bound missing readings by zero and one before differencing. Use integer counts of reports for the threshold. Report definite passes, definite shortfalls and unresolved cases among calls, missed definite passes, plus lower and upper average gains over staying across all starts. Bounds are conservative per start. They are not confidence intervals. Report whether apparently better probabilities translate to better calls. Windows sharing an issue or station are dependent. No significance claim, automatic calibration, weather alert or change to the atlas follows from these data.
