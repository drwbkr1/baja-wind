# If we want noon to 2 PM outside, should that change the drive?

**It depends on the week.** In the main two weeks, using the noon forecast to choose the destination added two successful noon outings over 16 simulated decisions. In the earlier three weeks it cost eight over 24 decisions. Both comparisons use the raw wind forecast. The atlas lets you [try a specific time](operations.md#comparing-an-outing-with-staying) without changing a recommendation.

Consider a five-day stay. One beach has calm mornings, another calm afternoons. If you can go outside at any time, both might offer five useful days. If you have a regular noon break, only one beach might work. Does choosing the destination for that break actually help?

## Two decisions, one outcome

For each station pair we considered both directions. A move required at least one additional forecast day with a qualifying two-hour window. We assumed setup by noon on Tuesday, then four full days through Saturday.

- **Flexible choice** kept the [original decision](two_hours.md#would-we-move) based on any two consecutive hours between 9 AM and 5 PM local. On the first day away, only starts from noon onward counted.
- **Fixed choice** used the same rule with a single start time every day. Noon was the [primary comparison](outing_design.md).
- **Verification** scored both decisions on the same noon to 2 PM reports at each end. All twelve scheduled ten-minute wind speeds had to be at or below 9 mph. Staying has zero gain. For a drive, subtract usable dates at the starting station from usable dates at the destination. We sum these differences over all decisions. A negative total means fewer outings than staying.

The main Monday issues were November 30 and December 7, 2026. The earlier issues were November 9, 16 and 23. There were four station pairs per issue, one northern and three southern. All 150 station dates had all twelve noon readings. Tests on the other start times retained missing reports.

![Change in noon outings per decision. Raw IFS gained 0.125 in the main weeks and lost 0.333 in the earlier weeks. Local history improved both periods.](summary/outing.svg)

## What did we gain over staying?

Each number below is a total across 16 or 24 decisions. The figure divides the change between the two rules by the number of decisions in that period.

| Forecast or baseline | Main flexible | Main noon | Earlier flexible | Earlier noon |
|---|---:|---:|---:|---:|
| Stay every time | 0 | 0 | 0 | 0 |
| Raw IFS | 0 | +2 | −4 | −12 |
| Speed and time | 0 | 0 | +1 | −15 |
| Add direction | +2 | −1 | −3 | −11 |
| Add terrain and open water | +1 | +2 | −4 | +1 |
| Reverse exposure bearings | +4 | −2 | −4 | −12 |
| Local speed correction | +2 | +4 | −4 | +4 |
| Local October frequency | 0 | +7 | 0 | +21 |

**Raw wind.** For the main weeks, the noon rule kept the five drives from the flexible choice and added two on the first issue, both in the south. One gained two noon outings and one tied. Across the seven drives there were three gains, two ties and two losses. The rule missed three of six possible gains. In the earlier period it added six drives. Four lost dates, one tied and one gained. None of these counts charges an additional cost for the drive.

**Geography.** We reused the [two-hour models](two_hours.md#does-local-geography-help) trained on four October weeks in the opposite sector. Adding upwind terrain and open water to direction improved the fixed noon decisions by three dates in the main weeks and twelve earlier. All of that difference came from the south. In the north the two models made the same choices at noon and both finished below staying in each period. The geographic model's main result matched raw IFS at +2. Its advantage over its own flexible rule also depended on time. At a 2 PM start it lost eleven dates in the main comparison. The [full results](summary/outing.csv) include all seven starts, both regions at noon, the individual weeks and reversed bearings. The sample is too small to select a preferred model or hour.

**Local history.** Using only the fraction of successful October windows at each station and start time gave the largest noon gains. A follow-up count found that it favored exactly the same three directed trips each week. Its 15 drives covered only three routes. Success on familiar station pairs may reflect a persistent local difference. This baseline needs observations at the target and cannot establish skill at an unmeasured beach.

## What the numbers mean

The raw rule screens both hourly forecast speeds at 9 mph. The logistic models, fitted with training-only standardization and a ridge penalty of 0.01 on slopes, require at least 0.5 probability of twelve passing readings. The two historical frequency baselines use the same cutoff. We kept the original fits and full donor sets. Predictions and both sets of calls were bound before attaching the evaluation readings. The stations and weeks were already familiar from other studies. Historical retrieval cannot establish what reached a camper before departure.

When testing other hours, a start before noon on Tuesday is lost to setup at the destination. One excess reading establishes failure. If readings are missing with no excess, that station date can either pass or fail. We combine the signed contributions of each station, date and start before bounding the total. If two decisions use the same missing reading in opposite ways it cancels. The ranges describe missing reports alone.

Actual camps, road access, gusts, travel effort and the atlas's full comfort and stability tests are outside this station comparison. Discrete reports cannot prove uninterrupted calm between samples. Instrument exposure, reporting conventions and assimilation remain limitations. The repeated alternatives share weather. No winter observations or reserved location were used.

## Reproduce

- In the [CSV](summary/outing.csv), filter to one period, issue group, sector, start and method. Use `extension` for the two main weeks and `development` for the earlier three. An `all` row already pools the corresponding issues or regions. Each start describes a separate scenario. [Python exercise](learning.md#103-what-if-we-have-to-start-at-noon).
- `possible` counts definite opportunities to gain a day and `unresolved` counts uncertain ones. For each choice rule, `met`, `lost`, `tied`, `unknown` and `tie_or_loss` partition calls. The last two distinguish a possible gain from a possible tie with no chance of a gain. `missed` counts definite gains foregone. The low and high columns give signed totals against staying. `change` compares fixed with flexible choices and `vs_direction` compares fixed with the fixed direction model.
- Public checks from the repository root are `python -S -m unittest discover -s research -p test_outing.py`, `node --test research/test_planner.js` and `python -S research/outing_chart.py`. Add `--write` to rebuild the figure.
- With the private [development panel](local_hours.md), its source files, NumPy and Node, run `python research/outing.py --verify`. Add `--save` to retain the report under `data/experiments/outing-v1`. The [script](outing.py) checks the previous forecasts, decisions, locations, calendar and original flexible counts. An independent check read nine forecast files and six station files, reproduced the 1,050 two-hour labels, checked scores and decisions and enumerated missing outcomes to verify all 363 grouped rows.

Modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Station reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). Produced using Copernicus WorldDEM-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA. All rights reserved. Shorelines from GSHHG 2.3.7 by Paul Wessel and Walter H. F. Smith. [Geographic credits](exposure.md#data-credits-and-spatial-conventions).
