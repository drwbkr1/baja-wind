# Two La Paz stations, one wind forecast

**December 15, 2026 UTC · Exploratory comparison.** Seven IFS runs gave the same wind series for two locations **7.56 km apart**. In three November weeks, the airport and the Mexican weather station reported speeds at least 2 mph apart in **79 of 151** matched hours. A model using terrain and ocean exposure failed to predict a gap that large even once. So did both models using local history.

For the [atlas](operations.md#other-camps-with-the-same-forecast), a shared point is a reason to compare access and look for shelter on arrival. The forecast gives no basis for a wind-driven move between those camps. This study cannot tell us how exposed either campsite is.

![The airport reported at least 2 mph more in 60 hours, SMN in 19. The remaining 72 gaps were smaller. For both time matches the local hourly baseline had the lowest average error.](summary/shared_cell.svg)

[Design](shared_cell_design.md) · [Report counts](summary/shared_observed.csv) · [Model errors](summary/shared_scores.csv) · [Timing and threshold checks](summary/shared_diagnostics.csv) · [Python exercise](learning.md#46-when-does-a-reporting-increment-matter)

**Follow-up.** The [airport code audit](reporting.md) checked the original wind groups, allowed for the special calm code and compared earlier and later SMN readings. The 149-hour timing subset excludes two of the original 151 matches. The results below retain the original half-knot assumption.

## Would it change a camping decision?

At the default settings, sustained wind above 9 mph prevents an hourly comfort score of 80. A lower speed still needs a gust check. In 48 matched hours only one report exceeded 9 mph. The airport was the higher one **47 times**. The difference could reflect both local conditions and how instruments report them.

The airport reported whole knots. Eight knots is about 9.2 mph. In a follow-up, we varied the airport value by up to half a knot in either direction, with a floor of zero. Only **30 of the 48** original splits held throughout. We counted only original splits that survived, excluding new ones created by a shift. Under the same stress test, 53 of the 79 gaps of at least 2 mph remained that large in the same direction. Half a knot illustrates sensitivity to numerical precision. The true measurement uncertainty remains unknown.

Over three days, five of six windows met the daily coverage requirement. Only two had all 24 targets. The airport reported the higher average in all five. One gap reached 2 mph and none stayed that large throughout the stress test. Restricting reports to the same clock minute left **zero qualifying windows**. We cannot infer a reliable relocation advantage from this sample.

## Did the geographic model help?

The quantity to predict is airport speed minus SMN speed. A shared forecast predicts zero. Error is the absolute distance between predicted and reported differences, averaged over matching hours or qualifying windows. A correct ordering can still miss the size of the gap.

| Method | Hourly error, mph | Order correct out of 151 | Three-day error, mph | Order correct out of 5 |
|---|---:|---:|---:|---:|
| Shared IFS | 2.213 | 0, all tied | 1.180 | 0, all tied |
| Terrain and ocean | 2.246 | 82 | 1.240 | 1 |
| Opposite bearing | 2.190 | 65 | 1.133 | 4 |
| Local average gap | 1.976 | 107 | 0.648 | 5 |
| Local average by hour | 1.921 | 110 | 0.648 | 5 |

One reported tie receives no ordering credit. The local hourly average improved the hourly error by 0.292 mph relative to predicting zero. Most of that gain was already available from a constant gap. Both local methods always favored the same station over three days. There was no reversal to detect. An opposite-bearing check doing slightly better than the intended terrain model gives little reason to credit directional shelter.

The [frozen ridge models](exposure.md#fixed-comparisons) trained on October data from Playas Rosarito, San Quintín and San Felipe. They use forecast speed, lead, UTC hour and wind components. We recomputed the upwind horizon and ocean fraction at both La Paz catalog positions. With no geographic terms the two predictions always tied. The opposite-bearing fit samples terrain and water 180° away while keeping the wind components unchanged. Three matched hours took a geographic input outside the training range for the primary model, one for the opposite check. We kept them all.

The local models need past readings at **both** sites. They use 205 of 224 targets from the four Monday runs starting October 5–26, including 25 or 26 examples per nominal UTC hour. The average gap was +1.02 mph. We skipped the November 2 run. The three test runs started November 9, 16 and 23 at 00 UTC. Each had 56 hourly targets, of which 55, 50 and 46 matched. Repeated hours in one place share weather and instrument characteristics. This was a retrospective test on a familiar region.

## How much do the clocks matter?

We used [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/request/download.phtml?network=MX__ASOS) routine airport reports for MMLP and [Servicio Meteorológico Nacional, CONAGUA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php) station LA_PAZ. This was the sole airport and station pair sharing a December point among individually eligible locations in the [earlier screen](airport_screen.md). That study deliberately excluded comparisons inside a geographic group. Both sites remain in one group.

- Match the nearest routine report within 20 minutes of each 16–23 UTC target. Use the nearest scheduled ten-minute SMN mark, earlier on halfway ties. Compare UTC timestamps at minute precision. All 17 test losses were at the SMN step. The station file includes seconds. Two reports within the same minute need not cover the same interval.
- Of 151 matches, 95 fell in the same minute and 56 were one to five minutes apart by that clock. **All 95 same-minute airport reports were 20 minutes before the nominal forecast hour.** For this subset, 49 gaps reached 2 mph and 31 pairs straddled 9 mph. Clock agreement between reports cannot establish alignment with the forecast hour.
- In a follow-up after seeing 20 airport zeros and three SMN zeros, we scored the 129 pairs with two positive values. All 48 threshold splits remained. The constant gap's error was 1.701 mph and the hourly method's 1.721. This changes which baseline leads. The original sample retains every valid zero.
- Monday–Wednesday and Thursday–Saturday give two windows per week. Predictions use all 24 nominal hours. A day needs at least six paired readings. The three daily averages carry equal weight. Sundays enter the hourly comparison only. The November 26–28 window failed with five, eight and four pairs.

The stations' catalog elevations are 21 and 18 m. These are site metadata, separate from the heights of the wind instruments. The available records do not establish sensor siting, averaging intervals, source independence or the cause of the gaps. Neither station measures conditions at a van. Keep Ensenada reserved, confirm measurement conventions and check a second pair on fresh dates before testing any change to the planner.

## Reproduction and credits

The public checkout can reproduce the figure and exercise and run [synthetic tests](test_shared_cell.py) with Python 3.12.

```sh
python -S research/shared_cell_chart.py
python -S -m unittest discover -s research -p test_shared_cell.py
```

For an exact replay use the [geospatial environment](exposure.md#reproduce-the-experiment), original private pilot and airport screen, December 15 01 UTC archive cutoff, static geography and frozen transfer report. The [driver](shared_cell.py) uses read-only SQLite access. It verifies the receipt lists, relevant downloads, point identities, source hashes, units, training donors and study design. The design was written locally before calculating these paired differences. It has no independent registration timestamp.

```powershell
$python = "data/experiments/exposure-v1/env/Scripts/python.exe"
& $python research/shared_cell.py --verify
& $python research/shared_cell.py --save
```

The first command checks all three public tables. The second preserves a private report named by its contents. The report holds the input receipts, profiles, matched times, missing reasons and individual predictions. In the CSVs, `targets` is 1 for an hour and 24 for a three-day window. Blank error fields mean no comparisons. The two geographic methods use labels `both` and `opposite`. The two local baselines use `constant` and `hour`.

We converted airport knots to km/h by multiplying by 1.852, then divided both sources by 1.609344 for mph. The [airport archive checks](airport_screen.md#inspect-and-reproduce) and [SMN credit](https://wwwsmn.conagua.gob.mx/es/terminos-y-condiciones) apply. Both report series and the forecasts were acquired in December after the target dates. No real-time availability is implied. Modified ECMWF IFS via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Both points returned identical fields for all 168 hours per run, including the same missing gust at initialization. Gusts play no role in this test.

The [surface and shoreline credits](exposure.md#data-credits-and-spatial-conventions) apply, including GSHHG 2.3.7 from Paul Wessel and Walter H. F. Smith. Produced using Copernicus WorldDEM-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA. All rights reserved. No endorsement is implied.
