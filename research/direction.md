# How much does a turn in the wind change the shoreline view?

**Autumn station replay · December 31, 2026 UTC**

At San Felipe the forecast came closer to the reported wind direction than at any other station, with a mean error of 15°. Yet taking the reported direction instead of the forecast changed the share of ocean samples by at least 25 percentage points in **36 of 106 hours**. At San Quintín the average error was 19° and the same check flagged **zero of 104 hours**. The shape of the shore and where the wind comes from both matter.

![San Felipe had the smallest average error and the most frequent large differences in mapped ocean share. The two measures vary across six stations.](summary/direction.svg)

[View the counts](summary/direction.csv) · [Try it in Python](learning.md#120-how-close-are-two-compass-directions) · [Use Upwind in the atlas](operations.md#compare-the-upwind-shoreline)

## How far off was the forecast?

In 596 daytime station hours with observed and forecast speeds of at least 5 mph, the forecast landed in the **same compass sector 223 times** (37%). Counting the sector on either side added 234 hours. Another 139 (23%) fell outside all three, including 14 errors of at least 90°. These are hours in a reused development sample. They cannot tell you the probability of a turn at a particular beach.

| Prediction on the same 596 hours | Mean absolute error | Median | Within 22.5° | Same or adjacent sector | Ocean share differed by ≥25 points |
| --- | ---: | ---: | ---: | ---: | ---: |
| IFS | 23.01° | 15.00° | 380 | 457 | 104 |
| Typical October direction at that station and hour | 43.46° | 35.45° | 207 | 280 | 128 |
| IFS rotated by the station’s October offset | 22.56° | 14.23° | 384 | 466 | 108 |

The adjustment reduced pooled mean error by 0.45°. Leaving out one forecast week at a time gave reductions of 0.24° to 0.65°. It helped on three of six stations and three of five issues. At San Felipe, large differences in ocean share rose from 36 to 45 hours. At La Paz they fell from 27 to 21. **Keep the original bearings.** A single station offset would also need local history that most camps lack.

### Why show neighboring directions?

A turn from 359° to 1° is only 2°. A turn from 11° to 12° is even smaller, but crosses from N to NNE. The atlas rounds into 16 equal sectors, so two different sectors can be very close. Adjacent sectors can also be nearly 45° apart. This explains why 457 sector matches including neighbors exceed the 380 comparisons within 22.5°.

The station experiment holds **one point** fixed and looks in two directions. Each sector contains 120 GSHHG land or ocean samples along three lines at 250 m intervals to 10 km. A change of 30 samples is 25 percentage points. The water percentages come from a map. No one measured shelter or ocean fetch at these hours.

The atlas answers a different question. For **two points**, a camp and its model point, does a pronounced difference persist if the wind comes from one sector to either side? Both GSHHG and OpenStreetMap must show at least 75% ocean at the same end and at most 25% at the other. With a land pin on both maps and complete neighboring samples, **Varies by direction** flags a change on either side. A contrast that persists can still disappear with a larger turn. Neither outcome changes wind, comfort or the saved trip.

## Who made it into the comparison?

The [analysis plan](direction_design.md) reuses the [local hours panel](local_hours.md). Fit on four Monday 00 UTC IFS runs from October 5–26, skip November 2 and evaluate five from November 9 through December 7, 2026. Each run contributes Tuesday through Saturday, 9 AM to 5 PM local time, eight hourly starts per day at each of six stations. The historical runs use land selection. These are retrospective matches. The [winter evaluation](protocol.md) remains separate.

Of 1,200 planned comparisons, 18 had no report in UTC minute 00 and two lacked a usable direction. All 20 were at La Paz. No scheduled minute was duplicated. The 5 mph rule removed another 584. All remaining rows had both October baselines. Restricting the observed speed changes which cases we see, so the main comparison cannot be used as a live filter.

| Rule | Hours | IFS mean error | Same or adjacent | Large ocean change |
| --- | ---: | ---: | ---: | ---: |
| Both speeds positive | 1,180 | 37.23° | 711 | 284 |
| Both at least 2 mph | 1,058 | 33.62° | 674 | 242 |
| Forecast at least 5 mph, report positive | 688 | 27.04° | 501 | 122 |
| Both at least 5 mph | 596 | 23.01° | 457 | 104 |

Only San Felipe and La Paz label wind direction in degrees. Taking just those two under the main rule gave 18.21° mean error and 63 large map differences in 207 hours. The four other headers name wind direction without units. Interpreting those as degrees gave 25.56° and 41 in 389. Location and labeling vary together. Dropping measured 0° and 360° under the main rule removed one hour and gave 22.96° overall.

We assume comparable wind source bearings. Instrument height, north reference, averaging window, timing, siting and independence from forecast assimilation need confirmation. One report cannot establish the direction throughout an hour. Repeated hours share weather, and the set of stations meeting the speed rule changes by day. Before testing any correction at camps, compare synchronized directions and speeds at two parked locations, including times the map shows little difference.

## Reproduce the result

The [script](direction_study.py) validates the frozen response receipts, station roster, forecast units, hourly clock and terrain record. It fits circular means of unit vectors using positive October speeds. The typical direction uses station and local hour. The offset pools observed minus predicted angles by station. It forms evaluation predictions before joining their reports. A second calculation using complex numbers and a separate timestamp match reproduced all 18 main station and method summaries.

From the repository root, the public tests and [chart](direction_chart.py) need Python 3.12 only.

```sh
python -m unittest discover -s research -p test_direction.py
python research/direction_chart.py --verify
```

In the [CSV](summary/direction.csv), choose one group at a time. The rows overlap. Use `raw` for all eligible IFS hours and `ifs`, `typical`, `rotate` for common support. The first five exclusion counts are missing or duplicated minutes, invalid speeds, invalid bearings and valid rows outside the screen. Unsupported fits are counted separately. The last five columns count hours within 22.5°, in the same sector, in the same or neighboring sectors, with error of at least 90°, and with ocean share differing by at least 25 points.

The full offline replay requires the private pilot, extension, archive hold registry, frozen terrain record and Node for local time checks. It verifies all 112 aggregate rows. The optional save flag also preserves inputs, fits and matched rows under the ignored experiment directory.

```sh
python research/direction_study.py --verify
python research/direction_study.py --verify --save
```

Modified ECMWF IFS via the [Open-Meteo Single Runs API](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We converted speeds and compared bearings with reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). See [GSHHG credits](exposure.md#data-credits-and-spatial-conventions) and the [second shoreline comparison](shore_pair.md).
