# Second drive replay design

**December 15, 2026 UTC.** Exploratory follow-up to the [autumn replay](stability.md). The original move counts, detour results and a December example are already known. Write down the comparisons before looking at the new counts. No independent registration or untouched evaluation set is claimed.

## Question

If a camper rules out the top wind pick, how often does a different camp pass the same wind and travel tests, and does that particular alternative still qualify in the next run? Separately, how often would the assumed travel costs themselves rule out the top pick but leave another option? The atlas always leaves the choice with the camper.

## Comparisons

- Use only the original eight autumn weeks, the 64 saved IFS runs and the later access review on the original pins. Require all issues, matching locations and dates, unchanged model cells, shared-cell consistency, complete scores and unchanged preferences. Omit the camp now on hold. Keep the revised fee classifications. Do not add new sites, collect new data or read winter observations.
- The main denominator is all 23 eligible starting camps on each of eight Mondays. Open the 00 UTC issue ten hours after initialization and the 12 UTC issue ten hours after its initialization. Use the next three full local dates from the first opening for both. Keep the actual retrospective receipt times separate. Repeat Tuesday through Thursday as a separate sensitivity check. Their windows overlap, including with Monday.
- Use the atlas defaults including free alternatives within 100 km, either coast and direction, and departure on the first date. Repeat at 200 km separately. Record stay, watch and move before travel adjustments. Among opening moves count those with any other qualifying camp and those with a different forecast cell from the leading destination. All destinations must already differ from the starting cell.
- For each initial wind candidate, assume setup by noon local time with 50 km added to the direct distance rounded up to whole km. Compare zero and 100 extra km at noon and 50 extra km with 3 PM setup. These are separate scenarios in the existing road and setup rules. The zero increment still rounds up. Do not assume a speed, infer passability or treat these as measured routes.
- Count one opportunity per origin and opening, even if several other camps pass. For a reproducible follow-up choose the closest passing alternative by direct distance, breaking ties by original wind order. Make that selection using only the first forecast. Report whether it shares the leading destination's cell, whether it is more than 10 km closer and whether the leading trip also passed under the same assumptions. Retain all route tests privately.
- Use the saved move check to test that exact trip again on the next issue, with the same hours, road estimate and setup. Report a repeat only if the full comparison still passes. Count material wind warnings separately. Record the same check for the lead when it passed initially. No substitution in the second forecast.
- Count unique ordered origin, leading and selected forecast cell triples per week for the passing alternatives. Retain week totals including weeks without alternatives. Report support across weeks and avoid pooling repeated assumptions, different radii or overlapping starts as independent trials.

This measures what the forecasts would have suggested. It cannot establish actual comfort, wind forecast accuracy, access, actual detours, the frequency of subjective vetoes or which drive a camper should make. Do not tune rules or trigger automatic fallback from this replay.
