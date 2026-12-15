# Do different parking spots get different wind forecasts?

**Three of four published overnight positions changed the rounded request. None changed the returned forecast point.** When we held the choice of camps fixed, the five-day decision stayed the same. In a separate live check, correcting one beach classification did change which drive the planner suggested.

## From a road line to an overnight report

The [earlier check](approaches.md) projected campsite pins onto roads. It found two areas where a road position changed the rounded weather request. A road can end well before the place where people park. We looked for reports of overnight stays with coordinates, starting with these two areas. One had two usable records. We could not confirm a second position at the other.

A published 2019 motorhome log yielded four matches on three beaches. The other two beaches provide context from the same source. This is a small, selected sample from one traveler account. We checked the printed pages against the coordinate transcription and excluded an entry whose description conflicted with the heading. All four positions differ from the original area references, by about 90 to 890 m. None establishes a current entrance, access or permission to camp. The [design](overnight_design.md) and private inputs were fixed before collecting the alternate forecasts.

## What changed in the forecast?

For each of seven autumn Mondays we compared each position against its original area pin. We made the same comparison separately under each [grid selection method](grid_choice.md). The atlas uses land selection. The nearest-point setting is experimental.

| Selection | Positions with different requests | Different model points | Different hourly series | Largest absolute five-day Daytime change |
|---|---:|---:|---:|---:|
| Land | 3 of 4 | 0 of 28 | 0 of 28 | 0 points |
| Nearest | 3 of 4 | 0 of 28 | 0 of 28 | 0 points |

The three changed requests involved two areas. Five distinct rounded coordinate pairs covered the original and alternate locations together. The repeated dates check the stability of the result. They add no new locations. Within each setting the full 216 hours of speed, gust and direction agreed, so General scores and comfortable daytime hours also agreed. This comparison does not require the two settings to agree with each other.

## What changed in the decision?

The [replay](overnight_study.js) opened each issue ten hours after initialization and compared the next five full local dates for all 27 possible starting camps. We moved one reference at a time. First we changed only the coordinates used for distance, then only the forecast and its grid point, then both. The original options were free camps within 100 km, either direction and coast, no road or setup estimate.

| Selection | Distinct issue and starting camp combinations | Combinations involving a tested area | Changed decisions among those combinations |
|---|---:|---:|---:|
| Land | 189 | 77 | 0 |
| Nearest | 189 | 84 | 0 |

A tested area must be the starting camp or a comparable alternative in at least one version of the decision. Each setting and scenario had 756 comparisons before removing repeats. With land selection, 105 involved the tested area and reduced to 77 distinct openings. With nearest selection, 112 reduced to 84. The set of comparable camps, order of qualifying drives, action and target all held across the three scenarios. Nearby winds can still differ behind a headland or dune. We have no local observations at the reported positions to measure that difference.

## Why the operational preview could still change

The field guide had used a headland as an area reference and omitted the beach from the beach filter. Two source accounts describe camping on the pebble beach. We moved that reference about 450 m to the historical overnight position and marked it as a beach. The pin remains approximate. Its rounded request stayed the same.

We checked the December 15 12 UTC atlas separately before and after the review. For each of the 27 starting camps we compared five days with the default preferences. Among all free alternatives no decision changed. With the free beach filter, one opening selected a different destination. Both choices shared a forecast point and gained nine comfortable hours before travel over staying. The newly eligible one was about 1.1 km closer in a straight line. Both carried the same 63 km road-distance cutoff. Neither approach was measured. The [planner](operations.md#compare-another-drive) now highlights that shared forecast. A closer pin can still require a longer drive.

A previous decision for the other beach stayed in place. The access check appears for saved plans affected by a changed pin or changed access evidence. We did not change the relocation tests or use this example to tune wind scores.

## Verification and reproduction

The [score table](summary/overnight_scores.csv) separates reports, areas and report-by-issue cases. The [decision table](summary/overnight_openings.csv) includes all comparisons, those involving the changed site, and distinct issue and origin counts. A switch means both outcomes are moves to different camps. A change in action includes a change to or from a watch. [Exercise 45](learning.md#45-does-a-new-request-mean-a-new-forecast) shows how to read the counts.

The [offline study](overnight_study.py) checks the frozen 27-camp grid panel and original forecast digests. It compares repeated controls with the earlier raw forecast values. A separate Python calculation checks local dates, scores, availability, qualifying drives, their order and each decision against JavaScript. The original degrees, minutes and seconds and both sets of raw weather responses were also checked independently. Only rounded, published locations went to the forecast provider. No user trips, raw positions or access records are distributed here.

Public tests use synthetic records and summary tables. Private reproduction needs the original [grid study](grid_choice.md) and pilot files, the retained travel log and receipt, the pinned selection and the 14 matched batches in `data/experiments/overnights-v1`. The optional `--fetch` action retrieves only absent study batches after checking the frozen inputs. It does not feed the atlas or continuous archive.

```sh
python -S -m unittest discover -s research -p test_overnight_study.py
python -S research/overnight_study.py --verify
python -S research/overnight_study.py --save
```

Forecast summaries derived from modified [ECMWF IFS single runs via Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
