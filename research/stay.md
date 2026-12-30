# Why stay if moving adds comfortable hours?

One five-day forecast offered **20 more comfortable hours before travel**. Even after a noon setup, the alternative still gained 17 hours. Why did the atlas favor staying?

The daily Daytime gains, rounded, were **+6, +42, +39, +8 and +4**. All five dates looked better, yet only two improved by at least ten points. The current rule requires three. The [Why? panel](operations.md#why-stay-here) makes that distinction visible. On the same camp's expanded card, [Compare with staying](operations.md#comparing-an-outing-with-staying) lets you try different setup times. The recommendation rules have not changed.

## How often do hours and the decision disagree?

We replayed each of 18 available forecasts at 32 starting camps. For each, the planner looked for free camps within 100 km in a straight line for the next five full local dates. It suggested 29 moves, favored staying 403 times and found no comparable alternative 144 times. The last group has no evidence for a comparison.

In **83 of the 403 stays**, the leading alternative offered at least five extra hours scoring 80+ after a hypothetical noon setup. Only six of those alternatives failed solely because fewer than three days had a ten-point Daytime gain. We also found 11 where a drop of more than ten points on one day stopped the move. A total across five days can hide a difficult afternoon.

![Of 403 stays, 83 had an alternative offering five additional hours after noon setup. The first failed check in 33 of those cases was the Daytime gain required for distance.](summary/stay.svg)

The chart groups stays by the **first** failed check. The [breakdown within the 83](summary/stay_reasons.csv) is a follow-up after seeing the total. Other tests can fail too. For example, a General gain below ten points was never first at 100 km. It can still appear in the app, which lists every failed check for the leading alternative.

## Would two strong days be enough?

We changed only the required number of ten-point gains from three to two in the replay. We kept existing moves and looked for the highest ranked newly qualifying drive where the original choice was to stay. All six added drives were already the leading alternative. They covered just **three distinct directed pairs** across six issues. All six retained five extra comfortable hours after noon setup. Their combined initial forecast gain was 57 hours. The original 29 drives covered nine pairs and also retained the required hours in every case.

| At 100 km | Earlier 16 issues | Dec 30, both issues | All 18 |
|---|---:|---:|---:|
| Starting choices | 512 | 64 | 576 |
| No comparison | 128 | 16 | 144 |
| Stay | 359 | 44 | 403 |
| Original move | 25 | 4 | 29 |
| Extra moves with two strong days | 5 | 1 | 6 |
| Hours gained on extra moves with noon setup | 40 | 17 | 57 |

**How often did another forecast support leaving?** We kept the same camps and the original five dates. We used the next scheduled issue only when it arrived before either camp started the first date. The last issue had no follow-up in this study. Some later issues arrived too late for that comparison even though there might have been time to check the wind before a real departure.

| At 100 km | Original moves | Extra moves |
|---|---:|---:|
| Proposals | 29 | 6 |
| No next issue in the study window | 1 | 1 |
| Missing next issue | 6 | 1 |
| Late receipt | 10 | 2 |
| Timely follow-up | 12 | 2 |
| Still gained five hours with noon setup | 12 | 2 |
| Passed all current checks with noon setup | 7 | 1 |
| Passed all checks with the two-day rule and noon setup | 10 | 2 |

The two added moves with timely follow-up were **the same route on two forecast issues**. Their forecast gains changed from six to seven hours and from ten to twelve. Only one passed the current three-day rule on the next issue. The 17-hour example came from the final issue, so it had no subsequent check here.

The separate 200 km search gave 45 original moves and four additional moves, all four on one route. Its two matched additions were the same examples as at 100 km. One of the 17 original moves with a timely update lost comfortable hours against staying. The two radii overlap and should never be added.

## What this can tell us

The three-day rule can exclude a trip with a large forecast benefit. We have too few distinct cases with timely follow-up to know whether changing it would help. The original decisions and the extra moves face different weather. Overlapping dates, shared grid cells and repeated endpoints make these counts dependent. The example that motivated this check appears in the sample. The next forecast can measure stability but cannot establish what the wind felt like at camp.

A useful field check would keep the original choice, record when a camper could actually leave and compare usable hours and the worst day at both ends. Keep examples where the drive lost hours as well as those where it helped. Keep those observations separate from the reserved winter study.

## Reproduce

- The [design](stay_design.md) fixes the comparison before counts. We used the [earlier manifest](repeat_design.md) and both December 30 issues for the same roster. The archive supplied 18 of 27 twelve-hour slots from December 17 at 12 UTC to December 30 at 12 UTC. We kept the nine missing slots. No raw observations, personal pins or saved plans entered the replay.
- [Initial decisions](summary/stay.csv) and [follow-ups](summary/stay_drives.csv) have separate rows for the full window, the earlier issues, December 30 and each issue. Choose one radius and period. The primary search used both coasts, either direction, no waiting, default comfort and no road entry. We subtracted destination hours before noon on the first date for the setup check. There is no route or access validation here.
- In the drive table, `led` counts choices that were first in the original ranking. `five` counts drives gaining five hours after setup. `net` sums hours across all proposals. `initial_net` and `next_net` use only matched proposals. The `next_three` and `next_two` columns count drives passing all wind and distance checks under each rule. Their `_noon` versions also require five extra hours after setup. [Python exercise](learning.md#105-how-often-do-extra-hours-change-the-plan).
- Public checks are `python -S -m unittest discover -s research -p test_stay.py`, `node --test research/test_planner.js` and `python -S research/stay_chart.py`. Use `--write` on the last command to regenerate the chart.
- With the private archive and roster, run `python -S research/stay.py --verify`. Add `--save` to retain a local record under `data/experiments/stay-v1`. The [script](stay.py) checks hashes, independently reconstructs daily scores from hourly speeds and gusts, and checks choices against the [application](check_stay.js). It verifies a fixed digest of the decisions before matching later forecasts. A second check ran all 33 timely comparisons across both radii through the planner and its outing calculation. With the built atlas, Playwright Core and Chromium, run `node research/check_stay.js` to test the interface offline.

Modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
