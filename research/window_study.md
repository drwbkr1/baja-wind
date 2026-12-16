# Would the weekend change the drive?

**December 16, 2026 UTC · Retrospective comparison**

Imagine browsing on Tuesday. You select Friday through Sunday. The old planner used the right length, but checked Wednesday through Friday. In **20 of 184 Tuesday comparisons**, the choice to stay or move depended on which three days we used.

| Same Tuesday forecast | Friday–Sunday favored staying | Friday–Sunday favored moving | No alternative |
|---|---:|---:|---:|
| Wednesday–Friday favored staying | 121 | 7 | 0 |
| Wednesday–Friday favored moving | 13 | 3 | 0 |
| No alternative | 0 | 0 | 40 |

The earlier window suggested 16 moves. The later one suggested 10. The difference of six hides how rarely the two lists agreed. Only three starts suggested a move in both windows. All three favored the same destination. The 20 changes involved seven distinct starting camps and six weeks.

**In the atlas** choose a range under **Later stays**. The [move comparison](operations.md#compare-departure-dates) uses those dates. For Friday through Sunday the daily scores, extra hours, travel cost and suggested camp all refer to that weekend. A saved move still checks Wednesday and Thursday at the starting camp.

## What changed on other opening days?

Each row compares days one through three with days three through five, using the same issue and starting point. Both windows include day three.

| Opened on | Neither suggests a move | Earlier only | Later only | Both, same camp | Both, different camps | Changed |
|---|---:|---:|---:|---:|---:|---:|
| Monday | 163 | 10 | 4 | 7 | 0 | 14 |
| Tuesday | 161 | 13 | 7 | 3 | 0 | 20 |
| Wednesday | 163 | 14 | 6 | 1 | 0 | 20 |
| Thursday | 170 | 6 | 6 | 1 | 1 | 13 |
| All | 657 | 43 | 23 | 12 | 1 | 67 |

Just eight starting camps accounted for all 67 changes. The same locations recur and dates overlap. The forecasts can tell us that the choice depends on the dates. They cannot tell us whether waiting helped in real wind, whether the road was open or whether the camper drove.

## Method and checks

The [design](window_design.md) followed a live calendar check and earlier drive studies. We reused the [frozen archive](drive_design.md) of October and November 2026 forecasts. The planner considered 23 starting camps over eight weeks at four 00 UTC issues per week, opened ten hours after initialization in simulation. Compare free camping leads within 100 km direct, either direction, default comfort settings, no entered driving distance or setup time. The same wind and travel criteria apply on both windows.

The [planner replay](window_study.js) checked every day of each saved baseline against the source forecast for the assigned camp. It repeated the later comparison with all earlier full dates removed and checked that the scores, winner, order, setup hours and wind examples agreed. The [Python audit](window_study.py) rebuilt both rankings from raw wind and gust values, local dates, distances, fee status and grid points. The earlier proposals reproduced the [existing counts](summary/map_shortcuts.csv).

The [weekly results](summary/window_starts.csv) give each opening day separately and pooled. The five outcomes partition `starts`. The `neither` column includes both stays and cases without an eligible alternative. The `changed` count includes moves in only one window or different destinations. Columns `origins` and `weeks` count distinct starting camps and weeks among changed comparisons. Use the pooled rows for these counts.

The first command uses public test data. The others need Node and the original private forecast archive and reviewed roster.

```sh
python -S -m unittest discover -s research -p test_window_study.py
python -S research/window_study.py --verify
python -S research/window_study.py --save
```

[Try the Python exercise](learning.md#53-how-many-weekend-decisions-changed). Counts derive from modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
