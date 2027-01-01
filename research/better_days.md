# Should most days be better?

**January 1, 2027 UTC · Stage 159 · Historical station study**

**Keep the current planner rule for now.** On a four-day stay, two excellent days can make a drive worthwhile even if the other two change very little. The planner needs three days with a Daytime gain of ten points. That check alone stopped three of six otherwise qualifying moves. Two of those three would have gained at least four hours in light wind. One would have lost time. All three came from two southern station pairs in just two weeks. Leaving one pair out reversed the average result.

Open **Menu → Wind research → Station trips → Better days** in the atlas or open [the comparison](gain_view.html) offline. Change **Station sample** to **Skip pair 2**, then restore **All pairs** and try **Hours only**. Each choice keeps the same forecast and station reports for both versions of the rule.

![The average four-day effect changes sign when the second station pair is omitted.](summary/better_days.svg)

## What changed in the four-day comparison?

We used the [design](better_days_design.md) recorded before recovering the missing forecasts. Monday's 00 UTC run is the primary forecast. Each row below uses the same 40 hypothetical starts. A stay contributes zero. A hit gained at least four equivalent hours of sustained wind at or below 9 mph over staying. A loss means the move clearly reduced that time. A shortfall can still have a small positive return.

| Forecast rule | Moves | Hits | Losses | Missed hits | Hours gained per start | With 5 h per move deducted |
|---|---:|---:|---:|---:|---:|---:|
| Stay every time | 0 | 0 | 0 | 15 | 0 | 0 |
| Full planner | 3 | 1 | 1 | 14 | +0.52 to +0.60 | +0.15 to +0.23 |
| Planner without majority | 6 | 3 | 2 | 12 | +0.97 to +1.12 | +0.22 to +0.37 |
| Comfortable hours alone | 15 | 6 | 8 | 9 | +0.15 to +0.56 | −1.72 to −1.32 |
| Hours plus majority | 7 | 3 | 3 | 12 | +0.55 to +0.71 | −0.33 to −0.17 |
| Hours plus at least half | 13 | 6 | 6 | 9 | +0.93 to +1.26 | −0.70 to −0.36 |

**Why the starting rule matters.** With hours alone, the majority check blocked eight moves including five losses. Its paired effect was **+0.15 to +0.40 hours per start**. The other planner checks already ruled out five of the eight, including four of those losses. The three remaining moves each had exactly two better days. Each also passed the full planner for three days. Together they would have gained 17.83 to 20.67 hours. Blocking them cost **0.45 to 0.52 hours per start**. We compared the same starts directly, so subtracting endpoints from the table can give a different answer.

The extra five-hour charge is an illustration of moving effort beyond setup. With it the full planner still gave up 0.07 to 0.14 hours per start relative to dropping the majority test. Leaving out week 3 or pair 2 reversed that cost-adjusted finding. No extra cost is applied in the atlas.

**Other explanations.** In the hours comparison, requiring a ten-point mean improvement selected the same trips as allowing a two-two split. Taking the largest gains in each week and sector at the strict rule's move count made exactly the same choices as requiring a majority. This sample cannot tell whether the day pattern added information beyond simply choosing larger gains.

## Change the forecast or the length of stay

Hours below show the effect of **adding** the majority requirement with all other planner checks in place. Both forecast runs use the same Tuesday start and the same reports. Each trip length uses a subset of the same weather.

| Stay | Monday moves stopped | Hours per start | Tuesday moves stopped | Hours per start |
|---|---:|---:|---:|---:|
| 2 days | 0 | 0 | 0 | 0 |
| 3 days | 0 | 0 | 1 | −0.18 |
| 4 days | 3 | −0.52 to −0.45 | 3 | −0.58 to −0.50 |
| 5 days | 0 | 0 | 2 | −0.49 to −0.37 |

The Tuesday four-day check again stopped two hits and one loss, now across three pairs in three weeks. One was in the north. The simpler hours comparison changed sign on Tuesday, losing 0.16 to 0.43 hours per start with the majority test. For the preferred five-day stay, the check made no difference using Monday's run. Using Tuesday's run, it stopped one hit and one loss. These are repeated cases, far too few to reset the threshold.

## How do simpler forecasts compare?

The [October models](local_hours_design.md) estimate sustained wind only. For Monday's four days, raw IFS suggested 15 moves with seven hits and seven losses. A local speed correction also suggested 15, with eleven hits and three losses. The direction model gave three hits in seven moves and adding terrain and ocean gave four in seven. Reversing the terrain bearings gave five in eight. The positive result from a deliberately reversed comparison weakens any claim that the terrain features captured how shelter works. The local correction requires prior observations at the destination. We have no basis to assume those gains transfer to an unmonitored camp.

## How the experiment works

- Six stations supplied five development weeks beginning November 10 through December 8, 2026. Four station pairs within 200 km yielded eight directions per week. One northern and three southern pairs qualify. One station has no eligible partner. As in the [earlier study](gain_size.md), the December 14 run pair is excluded. The reserved location and winter evaluation remain untouched.
- Three original Monday forecasts had gusts. We recovered two more Mondays and all five Tuesday runs. All seven matched the earlier returned model points, UTC hours, sustained speeds and directions exactly at all 168 leads. These are historical retrievals. We cannot say when each run was available for use in the field.
- Each comparison assumes two eligible sites, either direction, straight-line distance and noon setup on the first day. Daytime uses 9 AM through 4 PM local hourly scores. General gives 75% to Daytime and 25% to the remaining hours. The hours test requires a net gain of at least one forecast hour per day on average scoring 80 or higher. A move forfeits the first three destination hours. The full-day scores still include them.
- The planner also requires a starting Daytime score below 80, a destination at 60 or higher, an average gain of at least 15 plus 0.05 per km, a General gain of at least 10 and no day worse by more than 10 points. Python and the unmodified atlas agreed on all 320 comparisons before reports were matched. All earlier five-day model results matched at the five-hour minimum.
- Of 7,200 scheduled readings, 7,104 were available. Six ten-minute readings at or below 9 mph count as one equivalent hour. They need not be consecutive. We combined signed weights on shared readings before letting each missing reading count either way. A separate calculation from individual report slots reproduced all 891 rows of bounds. The ranges describe only missing readings. They say nothing about uncertainty in future weeks.
- Gusts enter forecast scores. The station outcome measures sustained wind only. It cannot establish the value of gust protection, sleep quality, road access or wind shelter at a van. The forecast model may already use station observations. These familiar weeks are exploratory. The next useful test needs new station pairs or simultaneous observations at camps, especially where two days carry most of a four-day gain.

## Reproduce the results

Select `omit=none` for the full sample. For the primary comparison, weeks follow calendar order and pairs follow the fixed station ordering. Removing a pair retains the original decisions.

- [Rule outcomes](summary/better_days.csv) include 17 choices. `relaxed` removes only the majority test. `hours`, `half`, `majority`, `mean` and `largest` are the simpler forecast comparisons. `low` and `high` give hours per start, and `cost_` fields include the extra charge.
- [Paired effects](summary/better_effects.csv) give the named rule minus its reference on the same starts. [Blocked moves](summary/better_veto.csv) have **total** hours for those moves. `all` starts from hours alone. `alone` keeps moves stopped only by the majority test in the full planner. `tie` and `earlier` are overlapping subsets of `alone` with exactly half better days or a pass for one day less, respectively.
- Try the [Python exercise](learning.md#159-which-moves-did-the-rule-actually-stop). The public files and standard library suffice for these checks.

```sh
python -S research/better_view.py --verify
python -S -m unittest discover -s research -p test_better_days.py
```

With the original [private archive](drive_update.md#how-to-read-and-reproduce-the-results), historical receipts, NumPy and Node, run `python research/better_forecasts.py` and `python research/better_days.py --verify` offline. The optional `--capture` on the first script is for initial acquisition only. New retrievals cannot replace the pinned historical receipts. Use `--save` on the second script to retain a local replay record. Use `node research/check_better_days.js` with the built atlas and Playwright to check the controls.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Baja Wind converted units, scored forecasts and compared decisions with station reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). [Terrain and coastline credits](exposure.md#data-credits-and-spatial-conventions).
