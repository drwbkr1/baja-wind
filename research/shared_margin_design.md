# Can a larger wind margin help us choose three hours outside?

**Stage 169 · January 1, 2027 UTC · Exploratory follow-up**

In the [earlier comparison](shared_start.md), the first three-hour start offered by both forecasts failed on 13 of 44 offers in the two main weeks. Two had a successful alternative in hindsight. At noon, six of 17 failures had a successful alternative. The aggregate results by week and station and the [two-hour comparison](two_hours.md) are known. This check fixes the new choices, fits and comparisons before calculating their results. The stations and weeks are familiar. This cannot serve as fresh validation.

## The same decisions

Reproduce all 150 autumn station-days, the two IFS runs per target day and the original 9 AM and noon choices. Keep 9 AM primary. Treat noon as a separate exercise. Use only the [same inputs and event definition](shared_start_design.md). No new acquisitions or winter data. Verify source receipts, clocks, wind units, stations, cells and the earlier selections. Preserve every abstention and unresolved event. Reproduce the earlier public counts before reporting the new ones.

For each shared start define its margin as 9 mph minus the largest sustained speed over three hourly slots and both issues. The latest-only comparison uses the same starts but only the second run for the margin. For each date compare four fixed choices among shared starts.

- **First** takes the earliest.
- **Widest** maximizes the two-run margin, breaking ties toward the earlier hour. This is the main alternative.
- **Latest wind** maximizes the latest-only margin with the same tie rule.
- **Last** waits until the last shared time regardless of predicted speed.

Choose once per station, date, setup and method. Freeze all starts before matching readings. Keep 18 ten-minute reports per three hours. One report above 9 mph establishes failure. With no exceedance, retain gaps as unknown. Count successes, failures, unknowns, abstentions and total hours delayed. Count changed outcomes against First in both directions. Bound changes in successes by allowing unresolved changed outcomes to go either way, with unchanged selections always worth zero difference. Report main and earlier weeks separately by period, week and station. This is a choice within one place. It says nothing about the cost of driving.

## Do the misses recur?

For First, count dates with one and with multiple confirmed failures among the six stations. Count dates with unresolved offers and the number of stations failing in more than one issue week. For each failed station-day, count whether another station also failed on the same local date, whether any of their excess readings fell in the same UTC minute, and whether that station failed on a different date in a different issue week in the period. Count these separately and show overlap. Missing or unoffered windows cannot rule out a broader event. Do not infer local causes from a missing counterpart.

## Does a simple margin transfer?

Predict failure of First, conditional on an offer. Fit only on resolved choices in the three earlier weeks, ending November 28. Score on the two later weeks, December 1–12. Fit separately for each setup. Primary transfer uses only stations in the other sector. Repeat using all stations except the target. Also show a same-station history reference that has access to the target's earlier measurements. The local reference has a different information advantage.

- The baseline is the donor failure rate with one added success and one added failure.
- The margin estimate splits the same training offers at one mph of margin. That step corresponds to five comfort points in the default linear wind penalty without gust penalties. Use the bin with margin at least one mph or the bin below one, as applicable. Shrink its failure count toward the donor rate with five equivalent offers, one workweek. An empty bin gives the donor rate. Repeat with the latest-only margin. No tuning.
- For the local reference use only the smoothed station rate. Compare each method to its donor baseline, using the opposite sector baseline for the local reference.

Freeze the probabilities before joining later outcomes. Report average squared probability error on the resolved offers, weighting each offer equally. For each method minus its reference also bound the average difference across all offers by assigning the same unknown result to both predictions. Negative favors the method. Separate pooled, weekly and station summaries. Count offers without bin support. Do not treat overlapping dates as independent or use results to calibrate live forecasts. No changes to alerts, saved plans or relocation criteria.
