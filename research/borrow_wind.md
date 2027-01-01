# Can a third station stand in for a campsite?

**Stage 162 · January 1, 2027 UTC · Exploratory station study**

When neither end of a trip had local history, applying a third station’s correction to both forecasts gained **0.98 to 1.14 light-wind hours per start** over raw IFS in the Monday comparison. All three added moves came from one southern pair. At the same time, the destination speed forecasts became less accurate. **Keep raw winds in the atlas.** A correction that helped a few decisions here could give a misleading impression of shelter at another beach.

![The combined gain from borrowing a correction depends heavily on one southern pair](summary/borrow.svg)

Open **Arrival day → Can another station stand in?** in [Station trips](gain_view.html). Change the forecast run or region, then try different sources of wind history. This comparison leaves the planner and saved trips alone.

## What a traveler could know

We recorded the [main design](borrow_wind_design.md) before computing new choices. We already knew the [arrival-day results](first_afternoon.md) and [daily rankings](daily_transfer.md). These are familiar autumn data that we use to plan further tests.

The six stations have distinct IFS land cells, three north and three south. Four pairs within 200 km use five of those stations as endpoints. For each pair we set both endpoints aside, even when they appear in other pairs. This leaves one other station in the same region and three in the other region. The third station need not be nearby or share either endpoint’s exposure.

Using only the four October Monday runs, we calculated the average observed speed minus forecast speed at each station. Of 960 training hours, 928 had all six readings. Each station contributed 144 to 160 complete hours. A borrowed correction gives each contributing station equal weight. The original [speed model](local_hours_design.md) instead uses logistic regression trained on the opposite region to predict the probability of light wind.

Each method used the same five Tuesday starts from November 10 through December 8, 2026, in both directions for each pair. We froze the run-specific forecasts and decisions before joining the scheduled observations. We compared Monday and Tuesday 00 UTC runs separately on the same dates. These historical runs do not establish real-time availability. We left the winter evaluation sealed.

## What changed on the road?

Stay from 9 AM to 5 PM each day or move and start at noon on day one. Move when the forecast offers at least five more light-wind hours over the five days. A stay earns zero. The 40 starts include reverse trips and repeated stations. A success gains at least five measured hours, and a loss finishes below staying. These are hypothetical choices using sustained wind. The live planner also considers gusts, distance, access and other checks.

| Monday forecast | Moves | Clear successes | Clear losses | Hours per start vs. staying |
|---|---:|---:|---:|---:|
| Raw IFS | 14 | 5 | 6 | +0.57 to +1.15 |
| Third station in the region | 15 | 8 | 5 | +1.69 to +2.15 |
| Three opposite-region stations | 14 | 5 | 7 | −0.08 to +0.47 |
| All four outside the pair | 13 | 5 | 6 | +0.45 to +1.00 |
| Speed probability model | 2 | 1 | 0 | +0.50 to +0.65 |
| Correct only the start | 18 | 8 | 6 | +1.72 to +2.13 |
| Copy the start’s correction to both | 16 | 7 | 6 | +1.12 to +1.65 |
| Local start and third station for destination | 11 | 6 | 2 | +2.10 to +2.40 |
| Correct only the destination | 6 | 3 | 2 | +0.46 to +0.76 |
| Both endpoints with their own histories | 13 | 8 | 2 | +2.32 to +2.79 |

The third station added three moves, all clear successes. It cancelled two, including one clear loss. In the north it changed no decisions. Removing pair 1 reduced the combined gain over IFS to 0.01 to 0.12 hours per start. Removing all trips involving endpoint 2 instead gave a **loss of 0.23 to 0.30 hours**. Every single-week omission left a positive gain. Omissions keep the training and choices fixed. A station omitted as an endpoint can still supply a correction for another pair.

On Tuesday the third station added three moves and cancelled three, gaining 1.93 to 2.34 hours per start over Tuesday IFS. Dropping endpoint 2 erased that difference. Tuesday covers the same weather, so it adds no independent weeks.

If only the starting station has a history, copying that correction to the destination cost 0.48 to 0.60 hours per start compared with correcting only the start on Monday. Borrowing a third station for the destination instead gained 0.15 to 0.50. That second change cancelled seven moves, including four clear losses and two successes.

Charging five additional hours for each move as a sensitivity check put the Monday third-station result at −0.19 to +0.28 hours per start relative to staying. The speed probability model made just two moves and scored +0.25 to +0.40 after the charge, but missed 11 of the 12 clear successes. The charge is hypothetical and separate from the morning already deducted.

## Why did speed forecasts get worse while some decisions improved?

Adding the same amount to both forecasts preserves their hourly difference before clipping at zero. It can still change which hours pass a fixed cutoff. For example, 9 mph at home and 8 mph away both pass. Add 1 mph to both and only the destination passes. Add 2 mph instead and neither passes. In this test the third station changed 254 of 1,600 starting classifications and 239 of 1,480 destination classifications on Monday, counting each use on each trip.

| Monday method | Destination speed error (mph) | Brier score | Change in five-day gain error vs. IFS (h²) |
|---|---:|---:|---:|
| Raw IFS | 3.26 | 0.297 | 0 |
| Third station | 3.52 | 0.357 | −68.78 to −55.71 |
| Opposite region | 3.21 | 0.325 | +62.17 to +69.34 |
| All four other stations | 3.25 | 0.332 | +23.98 to +28.50 |
| Speed probability model | No speed estimate | 0.199 | −135.38 to −109.60 |
| Each endpoint’s own history | 2.63 | 0.302 | −193.41 to −160.91 |

Lower is better in each column. The first two use the 1,442 complete destination hours after setup, counting repeated trips. The first measures mean absolute error against the hourly mean. The second scores the light-wind probability against each individual reading. The last compares mean squared error of the signed gain on **all 40 starts**. Squaring makes large misses especially costly. For the third station, this error rose by 98 h² in the north and fell by 106.94 to 124.37 h² in the south. Removing pair 1 raised the combined error by 24.33 to 28.68 h².

## A check prompted by the results

After seeing the concentration in one pair, we recorded a [separate follow-up](borrow_wind_followup.md). Could changing a common cutoff imitate the result without local knowledge? We applied fixed shifts to both forecasts and kept the measured limit at 9 mph. All six produced the same classifications as subtracting the shift from the forecast cutoff.

| Common shift | Monday hours per start vs. IFS | Tuesday hours per start vs. IFS |
|---|---:|---:|
| −3 mph | −0.43 to −0.27 | +0.88 to +1.00 |
| −2 mph | −0.38 to −0.22 | +0.72 to +0.80 |
| −1 mph | −0.09 to −0.05 | −0.53 to −0.43 |
| +1 mph | −0.76 to −0.61 | +0.82 to +0.86 |
| +2 mph | +0.50 to +0.56 | +1.72 to +1.90 |
| +3 mph | +0.38 to +0.48 | +1.94 to +2.38 |
| Reverse the third station’s correction | +0.81 to +1.21 | +1.12 to +1.25 |

Reversing the sign improved Monday’s result over raw IFS too. The paired difference from the intended correction was −0.22 to +0.13 hours per start. Reversing the sign also **reduced** Monday’s five-day gain error by 59.75 to 75.08 h² relative to the intended correction. Tuesday’s +3 mph control edged ahead of the intended correction by 0.01 to 0.04 hours per start while making three more moves. These checks weaken a physical explanation for the apparent gain. We have no basis to tune the cutoff from these weeks.

## Read and reproduce

Six scheduled ten-minute readings at or below 9 mph count as one equivalent hour. The 96 missing readings among 7,200 enter the [shared reading bounds](first_afternoon.md) once each, even across methods. The ranges describe missing reports only. Weather, stations, training sets and trip directions overlap. Stations may contribute to forecast assimilation and may differ from a campsite. We need more independent pairs and direct observations before using a correction in the field.

- [Decisions](summary/borrow_calls.csv) include all starts, hits, uncertain hits, losses and missed hits. Divide totals ending in `6` by six times `starts` for hours per start. [Destination errors](summary/borrow_errors.csv) also give threshold changes over all scheduled hours. Blank speed fields indicate a probability forecast.
- [Paired changes](summary/borrow_changes.csv) give method minus reference on the same starts. `trip_low` and `trip_high` are already in hours squared. [Follow-up controls](summary/borrow_controls.csv) compare each shift with raw and with the third station. Use `omit=none` for all cases in a region. Weeks are chronological. Pairs and endpoints follow sorted station identifiers. Donor 1 to 3 are sorted **within the opposite region**.
- [Try the Python exercise](learning.md#162-can-a-shared-wind-correction-change-a-decision). With the public files alone run the following from the repository root.

```sh
python -S research/borrow_view.py --verify
python -S -m unittest discover -s research -p test_borrow_wind.py
```

With the [original private archive and receipts](drive_update.md#how-to-read-and-reproduce-the-results), [arrival-day inputs](first_afternoon.md#reproduce-the-results), NumPy and Node, run `python research/borrow_wind.py --verify` offline. Use `--save` for the private record. Use `node research/check_borrow.js` with Playwright and the local atlas.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Baja Wind converted units and compared forecasts with station reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php).
