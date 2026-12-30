# Does checking the forecast again improve the time we pick?

December 30, 2026 UTC. Exploratory design fixed before acquiring new model runs or matching the new decisions to observations. The [original two-hour results](two_hours.md), including five dates with a failed first choice and another successful time, are known. The December availability inventory is known. This is separate from the [winter study](protocol.md). Use six familiar stations only.

## Two different questions

1. **Forecast change.** Use the 150 development station days from [the original comparison](two_hours_design.md), retaining its primary two weeks (November 30 and December 7 Monday issues) and earlier three weeks separately. Compare the same Tuesday through Saturday hours in the Monday 00 UTC forecast and that date's 00 UTC forecast. Retrieve the latter from the historical Single Runs API at the same station points. Preserve retrieval times, request parameters and hashes. Every download is retrospective. Assume both forecasts were available for this comparison only.
2. **Availability.** Use only the operational station archive through December 20 UTC. On December 15 through 19 local time, simulate an evening plan at 7 PM the day before and a check at 8 AM on the day. Use only 00 and 12 UTC runs received strictly before each check, at least six and under 24 hours from initialization. Choose the newest by initialization. Inventory both missing, either missing, same issue and updated separately. Score changes only when both exist and the second is newer. This is an upper bound on opportunities in the station archive. It does not establish campsite downloads, absence of other warnings, connectivity or device use. Do not look at December 21 or later observations or use other locations.

## Fixed choices

Keep Tuesday through Saturday daylight slots, 9 AM through 5 PM with starts on the hour up to 3 PM. Use local clocks. For the main analysis consider all seven starts. Separately remove starts before noon to simulate setup. Both hourly speeds must be at most 9 mph. No gusts, travel costs or overnight claims. Record all eligible starts on each forecast. Select the first pair in the earliest longest stretch, using the same rule on both dates. Save the original choice, the replacement candidates and the choices under three rules before joining observations.

- Keep the original choice even if it drops out, as a comparison only.
- Replan using the new forecast alone.
- Keep the original time if still eligible, otherwise use the new choice. This is the main alternative.

All rules stay at the same station. With no qualifying start offer none. Separate losing a forecast opportunity, newly offering one, shifting an existing choice and keeping it. Do not count an omitted outing as a success. Keep failures and unknowns in the totals. Compare methods on the same days. No training or threshold search.

## Scoring and limits

Use [the original twelve-report event](two_hours_design.md). For the December check, use the last version of each scheduled UTC minute in an accepted SIVEA receipt strictly before December 21 at 00 UTC. Reject a duplicated minute within that receipt, ties between receipts with conflicting values, reports seen before their timestamp and invalid speeds. A single measured excess establishes a failure. Without one, require all reports to establish a pass. Leave everything else unknown. Keep identity holds out.

For each rule count successes, failures and unknowns. For a shift count definite failed-to-successful and successful-to-failed changes, ties and unresolved outcomes. For additions and withdrawals count the event outcomes separately. Bound the net change in successful outings relative to keeping the original. An unchanged selection contributes exactly zero, including when unobserved. Bound changed choices conservatively, allowing an unknown to go either way. Among failed original choices with a confirmed alternative, count cases in which the update chose one. Also compare the two raw forecasts' binary mean squared error across identical fully observed two-hour windows.

Report dates, sectors, pooling and issue availability. Keep paired comparisons separate from missing issues. Overlapping windows, dates from the same issue and stations affected by the same weather do not supply independent replications. No automatic time shifts, new alerts, transfer claims or claims of continuous calm.
