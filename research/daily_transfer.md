# Can a wind correction travel across Baja?

**Stage 150 · January 1, 2027 UTC · Exploratory station replay**

On 96 daily comparisons, the original Tuesday forecast picked the calmer station 58 times. Training a correction on the opposite end of the peninsula and adding terrain and ocean exposure picked it 56 times. **Keep the regional forecast in the atlas.** These results give us no reliable way to adjust an unmeasured beach for shelter.

![Hourly wind errors, choices fixed and lost against IFS, and correct daily choices by model](summary/daily_transfer.svg)

Open [the offline explorer](transfer_view.html) locally or choose **Menu → Wind research** in the [atlas](operations.md#wind-research). Try switching from correct choices to extra wind while looking at the opposite bearing. [Python walkthrough](learning.md#150-why-did-every-choice-stay-the-same) · [Design fixed before fitting](daily_transfer_design.md)

## What could we know at a new place?

The [previous comparison](daily_order.md) reported 72 correct choices using an October correction specific to each instrument. Even choosing whichever station had been calmer in October scored 65. Both require local history. Many camps have none.

This time, we trained on three stations in the north to predict the south and vice versa. We excluded every instrument in the target region from training and standardization. We did use the target station's terrain and coast, which we can calculate in advance. The test reuses familiar autumn weather and instruments. It is a diagnostic for transfer, with no claim of independent validation at new camps.

### Smaller errors, unchanged decisions

The speed and time model reduced mean absolute hourly error from **2.89 to 2.54 mph**. Every choice stayed the same. The reason is mathematical. At any one hour, the model multiplies speed by a fitted number and adds a common adjustment for the hour and forecast day. Subtracting the two station predictions cancels the adjustment. Averaging over the same eight hours preserves that cancellation.

After seeing the result, we checked the fitted slopes for the full training groups. On Tuesday the model multiplied the original wind difference by **0.489 in the north and 0.536 in the south**. Monday's multipliers were 0.421 and 0.511. All were positive. No corrected speed reached the zero floor. Multiplication reproduced the difference for all 100 scheduled comparisons in each run within 0.000000001 mph. With different hours, separate regional fits within a pair or clipping at zero, that reasoning can fail.

### Did the upwind terrain help?

The primary test adds terrain and ocean to forecast direction, speed and time. It fixed **one** wrong choice and lost **one** right choice, both in the north. The combined model and direction alone picked identically across the southern pairs. The hourly errors were 2.685 and 2.688 mph respectively. Against original IFS, the combined model fixed two choices and lost four.

| Tuesday method | Correct / 96 | Chose at least 2 mph more wind | Mean extra wind | Mean absolute error in the daily difference |
|---|---:|---:|---:|---:|
| Original IFS | 58 | 23 | 1.46 mph | 4.10 mph |
| Speed and time | 58 | 23 | 1.46 mph | 3.79 mph |
| Add wind direction | 56 | 23 | 1.42 mph | 3.92 mph |
| Direction and terrain | 58 | 22 | 1.40 mph | 4.00 mph |
| Direction and ocean | 56 | 23 | 1.42 mph | 3.95 mph |
| Direction, terrain and ocean | 56 | 24 | 1.47 mph | 3.98 mph |
| Opposite bearing control | 57 | 22 | 1.09 mph | 3.96 mph |

Extra wind is the measured speed at the chosen station above the calmer one, averaged across **all** usable choices. Correct choices cost zero. A predicted tie costs half the measured gap. There were no ties in this table. The control retained wind direction but used geographic features 180° away. Its lower extra wind cautions against claiming a physical shelter effect. Opposite bearings can also encode real coast and terrain patterns.

The original and combined Tuesday forecasts both caught all 31 departures from the usual October order. One pair, Cabo Pulmo and Todos Santos, supplied 18 of those departures. Of the 65 times the usual station remained calmer, original IFS wrongly switched 38 times and the combined forecast switched 40 times. October order uses local observations only as a reference for this evaluation.

## Would it hold up elsewhere?

- **Dependence on the training stations.** For San Quintín versus San Felipe, omitting Cabo Pulmo changed 11 of 25 choices. The combined model gained one correct choice, from 13 to 14, while mean extra wind rose from 1.11 to 2.09 mph. In the south, dropping one northern station at a time produced 37 to 49 correct choices out of 71, compared with 43 using all three.
- **Agreement between fits.** All four versions of the combined model picked the same station in 67 of 96 comparisons. They were right 44 times and picked at least 2 mph more wind 13 times. The full model was right on 12 of the remaining 29. Agreement alone cannot assure a comfortable site.
- **Geographic coverage.** At least one wind-weighted terrain or ocean predictor was outside its training range in 237 of 600 southern forecast hours and 11 of 600 northern hours. In 70 daily comparisons at least one of the 16 station hours exceeded a limit. The directional and combined models each scored 41/70 there and 15/26 elsewhere. Being inside each separate range does not establish support for their combination.
- **Timing.** Compared with original Tuesday, the combined model gained two correct choices in week one, lost one in week two, tied in week three and lost two and one in the last two weeks. On the older Monday run, original IFS scored 61, direction 59, combined 60 and opposite bearing 56 out of 96. Both starts predict the same weather.
- **Missing reports.** Requiring all 48 matched readings per station per day left 76 comparisons. Raw Tuesday scored 49 and combined 47. Using only the report on the hour and requiring six hours gave 57 and 55 out of 94. In each comparison the models used the same evaluation days.

## Data and method

Four Monday 00 UTC forecasts starting October 5–26, 2026 supplied training examples. Each complete hour has six scheduled ten-minute readings. Tuesday predictions used training days zero through four, with 456 southern or 477 northern examples. Monday used days one through five, with 451 southern or 477 northern examples. Every station supplied at least 17 complete examples at each local hour. The October archive supplied Monday starts only. Day offsets match the leads of the later forecasts, with a one-hour seasonal change in the north.

The [ridge models](exposure.md#fixed-comparisons) estimate observed minus forecast speed, with a fixed 0.1 penalty on standardized slopes. The intercept is unpenalized. The [geographic features](exposure.md#predictors) measure the uphill horizon to 5 km and ocean share to 10 km relative to other bearings at the same location, multiplied by forecast speed. The wind vector uses forecast bearing. We used no measured wind direction. We fixed the predictions before matching to the observations for this comparison.

Five weeks beginning November 9 through December 7, 2026 supplied 25 Tuesday through Saturday dates. We excluded the late December 14 week. The two forecast starts are 24 hours apart. We averaged eight hourly predictions between 9 AM and 5 PM local time. Each [daily observation](daily_order_design.md#observation-and-reference-rules) needs at least six hours with at least four simultaneous ten-minute readings per hour. We counted each eligible pair within 200 km once per date. Separately, hourly errors use 1,180 complete hours out of 1,200 across six distinct IFS cells. Playas de Rosarito contributes hourly errors and training data but has no eligible daily partner.

The southern pairs share stations. All pairs share dates. Five weeks and two regions give little independent replication. Historical forecasts were retrieved retrospectively. Sensor height, averaging, exposure, possible assimilation and distance from camps limit interpretation. This study addresses sustained speed. Gust comfort, overnight conditions and the benefit of moving require separate evidence. The [winter protocol](protocol.md) and live scores are unchanged.

## Reproduce and inspect

- [Daily results](summary/daily_transfer.csv) include correct choices, changes against raw and directional predictions, departures from October order and wind differences. Pair numbers follow [the earlier table](daily_order.md#what-did-the-local-correction-learn). Weeks run chronologically. Wind magnitudes are blank below three comparisons.
- [Hourly errors](summary/transfer_hours.csv) use forecast minus observed speed for signed bias. [Training ranges](summary/transfer_support.csv) include every forecast hour regardless of observation coverage.
- [Omissions](summary/transfer_omissions.csv) use zero for all three stations. When testing the north, 1–3 omit Cabo Pulmo, La Paz and Todos Santos in order. When testing the south, 1–3 omit Playas de Rosarito, San Quintín and San Felipe. The changed count compares each fit with its full version. [Agreement between fits](summary/transfer_stability.csv) requires four choices of the same station with no ties.
- In a public checkout run `python -S research/transfer_view.py --verify` and `python -S -m unittest discover -s research -p test_daily_transfer.py`. The explorer and figure use only the public tables. The synthetic fit test runs with NumPy available.
- With the original private [replay inputs](daily_order.md#reproduce), run `python research/daily_transfer.py --verify`. Use `--save` to retain a private replay. Independent checks rebuilt the six geographic profiles, compared the raw reports and local clocks and reproduced all 86,400 hourly predictions using augmented least squares. No personal observations or held winter outcomes entered the analysis.

Modified ECMWF IFS via Open-Meteo, CC BY 4.0. SMN observations via CONAGUA. Produced using Copernicus WorldDEM-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA. All rights reserved. Shoreline from GSHHG 2.3.7, Wessel and Smith. [Sources, processing and licences](exposure.md#data-credits-and-spatial-conventions).
