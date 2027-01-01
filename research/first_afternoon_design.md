# Would a calmer first afternoon repay the morning spent moving?

**Stage 161 · January 1, 2027 UTC · Exploratory design**

We know the [five-day results](gain_size.md), [majority comparison](better_days.md) and [campsite setup examples](stay_time.md). Record these questions before breaking the station results into time windows. These already familiar development weeks cannot establish performance in a new season.

## Freeze decisions first

Recover the exact [autumn forecast panel](better_days_design.md) and [October models](local_hours_design.md). Five Tuesdays from November 10 to December 8, 2026, four station pairs within 200 km in both directions and five local dates per trip give 40 hypothetical starts. Recheck the historical IFS clocks, forecast points, training and test split, original choices and earlier totals. No new predictors or fitting on target weeks. Exclude December 14, the reserved site, winter outcomes and personal data.

Primary sample: all Monday 00 UTC raw IFS proposals for at least five more equivalent hours at or below 9 mph after noon setup over the five dates. Repeat the initial selection on Tuesday 00 UTC, holding the local dates fixed. Show each of the nine methods and the unchanged full planner separately. For the planner, count hours scoring at least 80 using forecast speed and gusts. Its decision and forecast hours must reproduce the actual app. The measurement target remains sustained wind for every method.

## Split the same drive into parts

Use the existing scheduled ten-minute reports. Six qualifying readings at or below 9 mph equal an hour, even when separated. For each drive subtract staying from moving in the following windows. End times are exclusive.

- First afternoon, noon to 5 PM at both ends. **Primary measure** is the average measured gain on selected drives. Count clear improvements, clear losses, exact ties and uncertain signs.
- Morning given up, 9 AM to noon at the origin, as a negative contribution. No destination hours count before setup.
- First day after setup, afternoon gain plus the morning given up. Show the first day at both ends from 9 AM as a separate no-travel comparison.
- Later four days from 9 AM to 5 PM, and all five days after setup. Show how often a better afternoon still leaves a first-day loss, how often a five-hour trip gain coexists with that loss, and when a positive full day turns into a first-day loss after setup.

For decision sensitivity, hold each five-day proposal fixed and add a requirement of at least one forecast hour gained **that afternoon**. Compare keeping those proposals with the original calls and with staying every time. Report gains and losses in afternoon, first-day and five-day hours per start, with declined drives contributing zero. Count clear five-hour successes retained and dropped and five-day losses avoided. This is a hypothetical comparison, never a new filter or an instruction to abandon a saved trip.

## Forecast skill and missing data

Compare errors on **all** starts so the models face the same trips. Also report errors for the fixed Monday raw selection, including when evaluating Tuesday. Score the signed first-afternoon difference, first day after setup and five-day difference separately. Compare mean squared error in hours squared. Primary skill comparison is Tuesday raw minus Monday raw for afternoon gain. Compare each fixed method with its earlier issue and with raw IFS for its own issue. Include the October local hourly rate as a station-specific baseline, the opposite-region hourly rate as a no-location baseline, and terrain and ocean features versus direction, reversed bearings and the local hourly reference. Keep planner scores out of the squared errors because their target includes gusts.

Bound all sums and paired error differences by using a single value for each missing station reading across its uses. For predicted gains a and b on the same trip, (a − y)² − (b − y)² equals (a − b)(a + b − 2y). Collect signed weights before assigning unknowns. Verify against a direct calculation. Distinguish missing readings from uncertainty about other weeks. Show both sectors and the combined sample, plus omissions of one week or one unordered pair for the primary Monday sample and the forecast skill comparisons. Check identities against individual report slots. Empty groups have counts and no mean. Never sum across sectors with different denominators or treat repeated routes, reversed starts, overlapping observations or alternative models as independent confirmations.

Publish aggregate tables, a figure and an offline comparison. No weather at a station establishes conditions at a van. This cannot establish station independence from model assimilation, usable roads, actual setup duration, sleep quality or gust protection.
