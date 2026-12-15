# How much notice did the wind forecast give?

**Three November 2026 issues, six stations.** Of 33 station days with two consecutive hourly speeds above 9 mph, the unadjusted forecast caught the first start within one hour **nine times**. It missed the event entirely on 21 days. It also predicted a spell on 13 of 52 days without one. A forecast of a windy afternoon is a reason to look at the hour-by-hour outlook. The precise start can be wrong.

![Forecasts on 33 days with a windy stretch and 52 days without one](summary/spells.svg)

## Can a five-day average hide the wind?

Yes, even in the forecast itself. The raw forecast averaged 9 mph or less on 15 of the 18 five-day windows, yet ten of those 15 contained a predicted spell. Of the 13 low-average windows with complete observations, nine had a spell in the station reports. Restricting further to the eight that also had a predicted spell, five had an observed spell somewhere in the window. Those five need not agree in time.

For the full 15 complete windows, 11 had an observed spell. The raw forecast called ten. Seven calls coincided with a spell somewhere during the five dates, four got the first date right, and three got within an hour on that date. A prediction on the wrong date can give little practical warning even if it correctly anticipates that the week will be windy.

## What we compared

The [exploratory design](spell_design.md) fixes the first-event rule and methods before calculating the counts. The same data informed earlier [terrain](exposure.md) and [sampling](sampling.md) analyses. These are retrospective development results.

- Use the six frozen SIVEA stations and their distinct ECMWF IFS land points via Open-Meteo. Check the source receipts. These historical responses were downloaded later. No real-time delivery or notification is implied.
- For the November 9, 16 and 23 Monday 00 UTC runs, take Tuesday through Saturday, 16–23 UTC. Divide km/h by 1.609344. On each date find the first pair of consecutive hourly values strictly above 9 mph. Repeat for the first such pair in the five dates, resetting at midnight. No pair can bridge the overnight gap. The evaluation clock can differ from the atlas's local 9 AM–5 PM hours.
- Score all methods against the same complete dates or complete five-day windows. Five of 90 station days lacked at least one nominal report. Three of 18 windows lost at least one date. For an observed event, count the predicted first start within one hour **on the same date**. A false call is a predicted event when none was observed. A wrong start time counts separately.
- Keep all fits fixed. Local methods use the target station's four October training weeks. The direction and geography models fit the opposite region, with a week separating the training and test periods. The geography version adds upwind hill and ocean exposure to the direction model. A constant forecast of no spell would miss all 33 and make zero false calls.

### Did geography help?

Against the direction model, geography gained two correctly timed days and lost four. It added one false call and removed two. The differences varied by region.

| Forecast | North within one hour / 16 events | South within one hour / 17 events | False calls / 52 other days |
|---|---:|---:|---:|
| Unadjusted IFS | 6 | 3 | 13 |
| Direction | 9 | 2 | 20 |
| Direction and geography | 6 | 3 | 19 |

Unadjusted IFS caught 1 of 11, 3 of 8 and 5 of 14 within an hour in the three issue weeks. Removing Cabo Pulmo and using the corresponding refits left 22 observed events. The geography model caught zero within an hour and predicted a spell at any time that day in only two cases. Direction alone caught four within an hour and unadjusted IFS caught six. Exclusion changes both the test panel and some donor fits. These checks provide little support for relying on the geographic correction.

Local bias correction timed 17 of 33 within an hour, with 17 false calls. Its advantage depends on having measurements at that station. The [paired coverage check](observation_gaps.md) illustrates why the same correction cannot simply be applied to an unmeasured camp.

### How much does the observation clock matter?

On the same 83 days with six readings in every hour, 33 days qualified by the minute-zero readings, 31 if four or more of six readings in each hour had to exceed 9 mph, and 18 if all six had to. The raw forecast still made 25 calls and caught nine starts within an hour for each definition. In a follow-up check, eight dates agreed across all three definitions. Ten distinct station days appeared in at least one set of nine. Run the study without arguments to reproduce this overlap. This sensitivity underscores the limits of treating one reading as a full hour.

## What reaches the atlas

The [camp forecast](operations.md#wind-at-the-current-camp) uses personalized scores including gusts. At the default settings sustained wind above 9 mph alone costs more than 20 points. A gust can lower the score even when the speed is below 9 mph. The station experiment omits gusts, uses another clock and cannot validate hourly comfort at a campsite or the decision to leave. Stations and weather episodes repeat across comparisons. We did not tune a threshold, change the wind model or add an alert.

## Reproduce

The [method table](summary/spells.csv) includes observed and predicted counts, correct absences and timing errors. The [paired changes](summary/spell_changes.csv) compare geography with direction on identical cases. The `low_mean` and `hidden` columns count raw forecasts at or below 9 mph on average and the subset with a predicted spell. The matched columns restrict each to complete observation coverage. Select one panel, window length, reference and subset before comparing methods.

Run `python -S research/spell_chart.py` to rebuild the figure from the public counts. Try the [short Python exercise](learning.md#42-when-did-the-wind-pick-up). With the frozen pilot and transfer files present, `python -S research/spell_study.py --verify` checks both tables. The optional `--save` records a private report with case details, input digests and code versions.
