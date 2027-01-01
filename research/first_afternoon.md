# Did a calmer afternoon repay the morning spent moving?

**Stage 161 · January 1, 2027 UTC · Exploratory station study**

On average, the 14 moves favored by Monday's raw forecast gained just over an hour of light wind after noon. Staying would have kept a little more than that before noon. **By 5 PM, six moves were ahead, six behind and two tied.** The five-day advantage came from later days. Open **Arrival day** in [Station trips](gain_view.html) to explore the comparison.

![Forecast and station hours for the 14 moves, split by time of day and region](summary/afternoon.svg)

## How to read the comparison

Take the same five dates, Tuesday to Saturday. Staying keeps 9 AM to 5 PM every day. Moving starts at noon on Tuesday and keeps the next four full days. Compare both places from noon to 5 PM first. Then subtract the light-wind time given up at the starting point that morning. Six scheduled ten-minute reports at or below 9 mph count as one equivalent hour. They needn't be consecutive.

We fixed the [design](first_afternoon_design.md), forecast selections and time windows before joining observations for this breakdown. These are familiar autumn weeks from the [previous study](better_days.md). Four station pairs within 200 km, both directions and five Tuesdays from November 10 through December 8, 2026 yield 40 hypothetical starts. The raw rule selects a drive when IFS forecasts at least five extra light-wind hours over the stay after noon setup.

| Hours per selected move relative to staying | Monday forecast | Station reports |
|---|---:|---:|
| Morning given up | −1.14 | −1.32 to −1.25 |
| First afternoon | +3.36 | +1.12 to +1.21 |
| **Day one after setup** | **+2.21** | **−0.20 to −0.04** |
| Days two through five | +11.29 | +1.82 to +3.32 |
| **All five days** | **+13.50** | **+1.62 to +3.29** |

Rounding is separate for each row. The bounds cover 96 missing readings out of 7,200 across the six stations. They say how much those gaps could change the totals. New weeks or places could produce quite different results.

- Eight drives gained time in the afternoon, four lost time and two tied. One clear afternoon gain still left a loss by 5 PM. If everyone could start at the destination at 9 AM, the mean first-day gain would have been 2.13 to 2.30 hours. The difference from noon setup reflects the destination morning.
- Seven moves finished ahead over five days, six behind and one was uncertain. Five clearly gained at least five hours and one more might have. None of the five clear successes began with a clear first-day loss.
- Four northern drives averaged **+2.50 hours on day one**, all from one station pair. Ten southern drives across three pairs averaged **−1.28 to −1.05**. Leaving out week 1, 2 or 4, or pair 1 or 3, changed the combined first-day mean from negative to positive.
- Selecting again on Tuesday's 00 UTC forecast yielded 14 calls, with +0.85 to +0.89 hours in the afternoon, −0.48 to −0.36 on day one and −0.23 to +1.35 over five days. These selections can differ from Monday's.
- The unchanged full planner called for **three** moves on Monday. Two gained time on day one, one tied and the mean was +1.44 hours. Two clearly gained five hours on the trip. The planner counts forecast hours scoring at least 80 with gusts included and has other checks. Observations here measure sustained wind alone.

## Should a move have to gain an hour that afternoon?

Adding that forecast requirement to Monday's raw rule kept ten of 14 moves. Of the four dropped, two lost time over five days, one clearly gained at least five hours and another had an uncertain five-hour result. Counting a declined drive as zero, the extra requirement improved the five-day outcome by **0.32 to 0.55 hours per start** across all 40 starts. Removing either the November 24 week or pair 1 reversed the sign.

In the north the extra requirement cost 0.68 hours per start. In the south it added 0.65 to 0.96. Applying it to the full planner removed one of its two clear five-hour successes. This is too dependent on the sample to change the live rules or revisit a saved decision.

## Did the later run or a more detailed model help?

Use the same starts for both forecasts, even when only one recommends driving. Predict **how many more light-wind hours** the destination offers from noon to 5 PM. A negative change in mean squared error favors the first method. This compares the size and direction of the forecast advantage, separately from the decision to move.

| Comparison on all 40 starts | Change in afternoon mean squared error (h²) |
|---|---:|
| Tuesday raw minus Monday raw | +0.167 to +0.233 |
| Tuesday direction minus Monday direction | −0.356 to −0.317 |
| Tuesday geography minus Monday geography | −0.186 to −0.137 |
| Monday zero afternoon difference minus raw | −4.567 |
| Monday local October hourly rate minus raw | −4.642 to −4.469 |
| Monday speed model minus raw | −5.688 to −5.677 |
| Monday direction model minus raw | −6.199 to −6.175 |
| Monday geography minus direction | +0.029 to +0.043 |
| Monday geography minus reversed bearings | +0.634 to +0.641 |
| Monday local speed correction minus raw | −7.317 to −7.183 |

The later raw forecast had higher error in both regions and in every single week or pair omission. On the fixed 14 Monday calls the difference was +0.071 to +0.167 h². The direction and geography models improved with the update across all starts. The two October hourly rates stay fixed across runs. Using the same donor rate at both stations predicts zero difference that afternoon. The local hourly rate selected ten drives with an average first-day result of −0.28 to −0.22 hours.

Adding terrain and ocean features to Monday's direction model reduced error in the south by 1.748 to 1.768 h² and increased it in the north by 5.417 h². Reversing the bearings did better overall than using the intended bearings. Even the simple local speed correction increased error by 0.267 h² in the north. The [October fits](local_hours_design.md) use the opposite region for transfer models. The local benchmarks need a history at the target station. Their performance cannot be assumed at an unmeasured camp.

For forecast gains a and b and measured gain y, the difference in squared errors equals `(a − b)(a + b − 2y)`. We combine the signed weights on each reading before trying both endpoints for missing reports. That gives each unknown one value across all the drives that use it. Reversed routes and shared weeks are dependent. The study cannot establish independence from forecast assimilation, gust protection, actual driving time or comfort at a van. The winter evaluation remains sealed.

## Reproduce the results

- [Hours](summary/afternoon_hours.csv) gives predicted means per move and station totals in ten-minute units. Divide `low6` and `high6` by six times `moves` for hours per move. Use six times `starts` for the outcome of the rule relative to staying. With no moves, the per-move mean is undefined.
- [Decisions](summary/afternoon_calls.csv) counts outcomes for the original rule and the one-hour test. [Effects](summary/afternoon_effects.csv) gives the latter minus the former in total ten-minute units. Divide by six times `starts`. `hit` means five extra hours over the trip and `loss` means fewer hours than staying.
- [Paired errors](summary/afternoon_skill.csv) compares each method to its named reference. `fixed` keeps the original Monday raw calls. `omit=none` keeps all weeks and pairs in the selected sector. Weeks follow calendar order and pairs follow the earlier fixed order.
- [Try the Python exercise](learning.md#161-did-the-afternoon-cover-the-morning). The public tables and Python standard library suffice to check the figure, offline data and tests.

```sh
python -S research/afternoon_view.py --verify
python -S -m unittest discover -s research -p test_first_afternoon.py
```

With the [private archive and pinned receipts](drive_update.md#how-to-read-and-reproduce-the-results), previous five-day replay, historical [gust forecasts](better_days.md), NumPy and Node, run `python research/first_afternoon.py --verify` offline. Use `--save` for a local record. The script checks earlier choices and five-day outcomes, recounts all windows from the scheduled readings and checks paired errors by direct subtraction. With Playwright and the built atlas, run `node research/check_afternoon.js`.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Baja Wind converted units and compared forecasts with station reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). [Terrain and coastline credits](exposure.md#data-credits-and-spatial-conventions).
