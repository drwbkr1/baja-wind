# Station benchmark v1

**Prospective feasibility protocol · 15 December 2026 UTC.** This version applies to the fixed winter slots below. The public Git history records the specification and implementation before the first eligible run. Keep later changes separately versioned and disclose them. The autumn pilot and every forecast already seen during development are excluded from this evaluation.

## Questions and limits

For the six previously studied stations, does a bias adjustment improve later speed forecasts, and does raw IFS correctly predict reversals of the usual ordering? How well does an hourly baseline transfer when it has never trained on the target region?

This is a small test of station wind speed and ranking, using one forecast model. The sites were selected during the pilot. Holding out a sector for fitting does not erase knowledge gained during that pilot. This study cannot establish van comfort, shelter at a new beach, a causal benefit of moving or a probability of safe conditions. Reserve independent places and later times for any future terrain model.

## Enrollment

Use Monday 00 UTC IFS runs only. All times below are UTC. The 12 UTC decision cutoff precedes every target hour. The system must have retrieved a validated run **strictly before** that cutoff. Model initialization, actual retrieval and target time remain separate. The scheduled study uses the archived receipt history. It does not claim that a camper opened the forecast.

| Purpose | Monday issues | Label receipt cutoff |
|---|---|---|
| Fit | Dec 21 and 28, 2026. Jan 4 and 11, 2027 | Before Jan 25, 2027 at 00 UTC |
| Separation | Jan 18, 2027 | Entire issue excluded |
| Test | Jan 25, Feb 1, 8 and 15, 2027 | Before Mar 1, 2027 at 00 UTC |

The one-week gap separates the last fitting targets from the test. There is a further week for final verification reports. Never fill a missed slot using a later issue or backdate a recovery. Keep the reason in the report. A late forecast can be useful for separate retrospective research. Binding the identities, coordinates and model cells to versioned digests prevents a silent geography change. A changed roster stops the study. A changed model point excludes the affected issue. No issue may be replaced after seeing its observations.

Use the existing private collector. Run `python research/prospective.py` for availability. It reads the roster, forecast geography and receipts without reading observations. After March 1 at 00 UTC and an observation refresh, run `python research/prospective.py --score`. It writes a new private JSON file under `data/experiments/station-v1/`. Keep inputs and reports private. The date check in the command is a workflow guard. It requires at least one subsequent receipt from a study station and records the first such receipt for each station or a missing value. A single receipt does not establish complete coverage. The underlying station data remain available locally for operational quality checks. Avoid inspecting reserved performance before follow-up closes.

## Timing and quality

- Target 16 through 23 UTC, eight samples a day for seven days, to preserve the pilot clock. These hours differ from the atlas's local daylight definition. Use 10 m forecast speed in km/h divided by 1.609344 to obtain mph. Do not score gusts until sensor timing and averaging windows are established.
- Check the stored forecast rows against the original responses. Rebuild observations in memory from the accepted reports. Use the latest revision received before the phase cutoff. Reject a timestamp first acquired before it purportedly occurred. Use only the first minute of each hour. If multiple distinct timestamps occur in that minute, reject the hour. Reject tied latest revisions with conflicting speed, including conflicts within a single file. Preserve missing values and valid zeros separately. The collector rejects reported speeds outside 0–150 km/h.
- A documented identity hold excludes the whole station history from geographic interpretation, even if the conflict emerged later. If a hold begins at or after the training cutoff, withhold all transfer estimates that would use that donor sector. This conservative rule prevents a future identity check from changing historical donor weights. Record each hold and retain any prior report. Report suspected sensor problems separately. Never select historical hours based on a current recency indicator or on whether a forecast was right.
- Require at least 20 matched training days at **each** UTC hour for each training station. Four weeks supply at most 28 days per hour. Report losses by cause. With fewer than two eligible training stations outside the target region, withhold the transferable estimate.

## Comparisons

The fixed north sector contains PLAYASROSARITO, SANQUINTIN and SAN_FELIPE. The south sector contains CABOPULMO, TODOSSANTOS_EMA and LA_PAZ. All six positions had distinct forecast points at design time. Pairs are fixed by great-circle separation of at most 200 km, with 100 km as a sensitivity analysis. The north contributes one pair and the south three. Only two southern pairs qualify at 100 km, giving at most 16 windows. Do not infer driving distance from these separations.

| Method | Information available at prediction |
|---|---|
| Raw IFS | The selected run's speed |
| Offset | Raw speed plus the mean observed minus forecast speed at that station during fitting, bounded below by zero |
| Station hour | Mean observed speed for that station and UTC hour during fitting |
| Sector hour | Inverse-distance weighted mean of eligible training stations' hourly means in the opposite sector. Weight by one divided by distance in km, with a 1 km minimum distance |

Only the first and last methods can be compared as transfer methods here. When comparing two sites, exclude both endpoint sectors from donor selection. Each donor contributes its hourly mean, so collecting more samples alone adds no weight. Coverage for the separate transfer comparison is independent of previous observation counts at the target. No tuning on test labels.

## Outcomes and reporting

1. Compare speed mean absolute error and signed bias (forecast minus observation) on common eligible test hours. Show the denominator out of 1,344 possible hours. Preserve the individual predictions and labels for paired comparisons.
2. Compare days 1–3 and 4–6 of each test issue. Compute the forecast gap using all 24 hourly predictions before selecting observed hours. Require at least six common measurements on each of the three dates. Average each day's observed A-minus-B gap and give the three daily gaps equal weight. A negative gap means A was calmer. The seventh day contributes only to speed results.
3. Count correct orderings, reversals and ties on common cases. Ties use absolute gaps below 0.000000001 mph, stay in the denominator and are reported separately. Show losses by reason out of 32 possible pair windows. In addition to the four-way comparison, report raw, offset and station-hour scores on their own common cases (`local`). Use this local set to count correct and false reversals of the station-hour order, even when observations in the opposite sector are unavailable.
4. Report spatial transfer separately for each sector and each test week. Use the opposite sector for fitting. Never count a member of a pair as an independent replicate of the same weather event. Show week-to-week variation and report both sectors before describing pooled scores. With just four test weeks, use descriptive counts and errors. No significance or reliability claim is planned.
5. Preserve missing, null, mixed and adverse outcomes. A method that reduces speed error but worsens ordering has failed to establish decision value. This study has no automatic path into the atlas. A later decision test must include driving effort, staying, missed windy afternoons and uncertainty.

The [autumn replay](learning.md) is available separately via `--pilot`. Its adjacent training and scoring weeks and retrospective retrieval make it development evidence. It cannot satisfy prospective enrollment.
