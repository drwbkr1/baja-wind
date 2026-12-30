# Can we count on two hours outside?

**Retrospective station study · December 30, 2026 UTC**

If a forecast suggests 9 AM to 1 PM, would it matter whether you started at 9, 10 or 11? In two weeks of station comparisons, **12 of 47 first choices** had at least one wind report above 9 mph. On five of those dates another two-hour window passed. Four of the five had a later start within the same forecast stretch.

The [atlas](operations.md#what-is-left-after-the-drive) now shows every available **2h start** after setup. The wind and gust scores still determine which hours appear. The station exercise uses speed alone. It gives us a reason to show the options, with no basis for promising which one will work.

![Of 47 station days, 30 passed the first two hours, 12 failed and five were unknown. Over the entire forecast stretch, 15 passed, 28 failed and four were unknown.](summary/two_hours.svg)

[Station results](summary/two_hours_blocks.csv) · [Other start times](summary/two_hours_timing.csv) · [Trip comparisons](summary/two_hours_drives.csv) · [Python exercise](learning.md#78-did-we-change-our-minds)

## What counts as two hours?

At each of six stations we considered seven local starts, 9 AM through 3 PM. A 9 AM start uses forecast speeds at 9 and 10. Both must be at most 9 mph. That is the upper speed limit for a score of 80 with the default preferences and gusts at or below 15 mph. Stronger gusts can lower the score even when the speed passes.

For the same start, we checked 12 station reports scheduled from 9 through 10:50. All 12 speeds at or below 9 mph count as a success. One higher report rules it out. A gap or duplicate minute leaves the result unknown unless another report rules it out. Observations at ten-minute intervals cannot establish continuous calm.

The main comparison uses Monday 00 UTC IFS forecasts from November 30 and December 7, 2026, for the next Tuesday through Saturday. On each of 60 station days we picked the first two hours of the longest qualifying stretch, preferring the earlier stretch in a tie. Thirteen days had no forecast option. Of the 47 offered, 30 passed, 12 failed and five were unknown. **Four of the 12 failures would have looked good from just the two reports on the hour.** Requiring all reports across the full stretch, sometimes eight hours, is a stricter test on the same days.

Picking the pair with the lowest maximum forecast speed instead gave 29 successes, 16 failures and two unknowns. Neither rule knew which minutes would have reports missing. We kept the unknowns in both counts.

### Could we have spotted an alternative?

We added a [follow-up check](two_hours_followup.md) after seeing the five dates with another successful start. Four had a later passing start in the original forecast stretch. The fifth had no passing start among the forecast options. Only one of the 47 station days had two separate qualifying stretches. Its first choice already passed. In the earlier three weeks, seven station days had multiple stretches. Of nine failed choices with another successful start, eight had one in the same stretch and one in a separate stretch.

A later start may share an hour with the first choice. Knowing afterward that it worked does not tell us when to reschedule in real time.

## Does local geography help?

We fit the models on four October Mondays, October 5 through 26, omitted November 2 and used November 9, 16 and 23 as a separate earlier comparison. These dates and stations were already familiar from [earlier experiments](local_hours.md). The [design](two_hours_design.md) fixed the new outcome and comparisons before fitting. This is exploratory work on historical downloads, separate from the [winter protocol](protocol.md).

The target is the probability that **all 12 reports** pass. We averaged the squared difference between each forecast probability and the zero or one outcome over the 410 complete windows out of 420. A lower Brier score is better. The raw forecast entered as zero or one. It passed 70% of those windows. The observed fraction was 46.8%.

| Predictors or rule | Brier score | First choices offered | Met | Failed | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: |
| Raw IFS speed limit | 0.3049 | 47 | 30 | 12 | 5 |
| Other region's October rate by start hour | 0.2514 | 60 | 33 | 22 | 5 |
| Larger of the two forecast speeds | 0.2146 | 38 | 24 | 13 | 1 |
| Speed, local start hour and lead day | **0.2056** | 45 | 29 | 13 | 3 |
| Also add wind direction components | 0.2238 | 48 | 30 | 13 | 5 |
| Also add upwind terrain and open water | 0.2288 | 48 | 29 | 14 | 5 |
| Reverse the exposure bearings | 0.2415 | 45 | 27 | 14 | 5 |
| Target station's October rate by start hour | 0.2333 | 60 | 35 | 25 | 0 |
| Target station's October speed correction | 0.2610 | 45 | 28 | 12 | 5 |

Each probability method offers its highest probability at or above 0.5, taking the earliest tie. The local speed correction adds the October mean error to each forecast speed and uses the same selection rule as raw IFS. The last two rows require observations at the target, rarely available at a new camp.

- The logistic models for the northern stations trained on 392 complete southern windows. Those for the south trained on 415 northern windows. We used training-only standardization and a ridge penalty of 0.01 on slopes. We averaged the east and north wind components across the two slots. The [exposure features](exposure.md) average the two speed-weighted anomalies for the upwind horizon and sea fraction. The reversed comparison keeps wind components intact.
- In the planned comparison, adding exposure to direction increased error in both the north (0.2160 to 0.2173) and south (0.2319 to 0.2408). The change also went against exposure in each week separately. In the earlier three weeks, the difference was small (0.2653 to 0.2658 over 620 complete windows out of 630).
- Omitting Cabo Pulmo from the southern training stations left 252 windows. Northern error rose to 0.3447 with exposure, compared with 0.2166 with direction alone. Even the speed and time model changed from 0.2007 to 0.2522. These few sites offer little support for transferring a correction to new camps.

## Would we move?

For each of four station pairs within 200 km, compare both directions on each issue. A date counts once if **any** eligible start passes, so a flexible day can succeed when the chosen time fails. Staying keeps all five dates. Moving cuts out starts before setup on day one. The experimental rule calls for moving if the destination offers at least one additional qualifying date. The atlas has its own wind, travel and stability rules.

With noon setup, four of the 16 comparisons had a confirmed extra day available. Raw IFS and the speed and time model made **the same 16 choices**. They found both northern gains, missed both southern gains and called for three moves in the south that lost days.

| Noon setup | Moves | Gained a day or more | Definitely lost days | Choices differing from raw | Mean extra days over staying |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stay every time | 0 | 0 | 0 | 5 | 0 |
| Move every time | 16 | 4 | 7 | 11 | −0.500 to −0.250 |
| Raw IFS | 5 | 2 | 3 | 0 | 0.063 to 0.125 |
| Speed and time | 5 | 2 | 3 | 0 | 0.063 to 0.125 |
| Add direction | 4 | 2 | 2 | 1 | 0.188 to 0.250 |
| Add exposure | 5 | 2 | 2 | 4 | 0.125 to 0.250 |

For exposure, the fifth move either tied or lost one day. A confirmed gain requires the destination minimum to exceed the origin maximum. For the upper bound subtract the origin minimum from the destination maximum. Average over all 16 comparisons with zero gain whenever the rule stays. Bounds describe missing reports only. The same stations and weather recur across directions and pairs. These are too few independent events to select a travel rule.

Moving setup from 9 AM to noon erased a confirmed first-day opportunity at the destination in six comparisons, counting repeats. Only one definitely lost the five-day advantage. In the earlier three weeks there were nine opportunities across 24 comparisons at noon. Raw IFS caught four in six calls with no definite losses. Speed and time caught three in five with no definite losses. Exposure caught three in six with one definite loss.

No actual drives, campsite readings, overnight conditions or gust outcomes enter this test. Instrument averaging, timestamp meaning and independence from forecast assimilation remain uncertain. More independent weather episodes and simultaneous observations at both ends of a drive would help separate useful timing information from chance.

## Reproduce the comparison

The public [code](two_hours.py), grouped tables and chart contain no station time series or personal trips. Choose one period, issue, sector and donor set in the tables. The `all` rows already pool the individual issues or sectors. Use `extension` for the two main weeks and `development` for the earlier three. In the trip table, choose one setup hour. `withdrawn` counts predicted moves dropped since 9 AM. `lost_first_day` and `lost_to_setup` count confirmed losses of a destination date and a five-day advantage respectively.

From the repository root, run the synthetic examples and check the public tables and figure. NumPy enables the model test.

```sh
python -m unittest discover -s research -p test_two_hours.py
python -S research/two_hours_chart.py
```

With the private [October through December archive](local_hours.md), frozen terrain inputs, Node and NumPy, run `python research/two_hours.py --verify --save`. The script checks the design notes, receipts, training inputs, forecast features and matched report counts. It hashes predictions and trip choices before joining evaluation readings and checks them again afterward. The private report records the fit, predictions, inputs, software versions and outcomes under a content-derived filename. The public CSVs use six decimal places for portability.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We converted units, formed two-hour windows, fit models and compared decisions. Station reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php).

Produced using Copernicus WorldDEM-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA. All rights reserved. Shorelines from GSHHG 2.3.7 by Paul Wessel and Walter H. F. Smith. See [geographic credits, terms and conventions](exposure.md#data-credits-and-spatial-conventions).
