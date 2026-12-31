# Can a shared forecast tell which site will be windier?

**La Paz station experiment and Baja map comparison · December 31, 2026 UTC**

The airport and the Mexican weather station in La Paz are 7.56 km apart. They received identical forecasts. The airport reported speeds at least 2 mph higher in 60 hours. The SMN station did so in **19 hours**. None of the models predicted any of those 19 large differences in the right direction.

The practical consequence is simple. If two camps share a forecast, a shoreline map can help you decide what to check on arrival. We have no basis for sending you to one of them for calmer wind.

![On 151 paired hours the local hourly average had the lowest mean error. Every forecast of a large difference favored stronger wind at the airport.](summary/pair_wind.svg)

[Model scores](summary/pair_wind.csv) · [Which site was windier](summary/pair_sides.csv) · [Camp comparisons](summary/pair_pins.csv) · [Python exercise](learning.md#122-which-station-did-the-model-miss)

## Would fitting the model locally help?

We predicted the airport speed minus SMN speed. A shared grid predicts zero. A local baseline uses the average October difference for that hour of the day. A ridge regression learns how the difference changes with the forecast speed, direction, time of day and hours since initialization.

The average by hour had the lowest mean absolute error, **1.92 mph**, against 2.21 for the shared forecast and 1.96 for the ridge model with wind and time. The local average never predicted a gap of 2 mph. That illustrates a limitation of relying on average error alone.

| Local ridge features | Mean error in mph | Correct large gaps / calls | Identified among 34 persistent gaps |
| --- | ---: | ---: | ---: |
| Wind and time | 1.962 | 27 / 56 | 17 |
| Add ocean | 1.963 | 27 / 54 | 17 |
| Add ocean and terrain | 1.972 | 26 / 53 | 16 |
| Average geography over three directions | 1.998 | 30 / 60 | 19 |
| Look in the opposite direction | 1.977 | 26 / 53 | 17 |

We count a call when the predicted difference reaches 2 mph in either direction. A hit requires a reported difference that large with the same sign. The three-direction model called 60 and got 30 right. Of the remaining 30, one had a large gap the opposite way and 29 fell below the threshold. Looking at the two stations separately was a follow-up prompted by the imbalance in observations. Every call pointed to the airport as windier.

The result varied by week. The wind and time model identified **zero of eight** persistent gaps in the first week, eight of twelve in the second and nine of fourteen in the third. It beat the hourly average on mean error in the latter two weeks. Its larger misses in the first week erased that advantage overall. With three weeks and one pair, we cannot infer general skill at new locations.

### What counts as persistent?

Of 168 possible daytime hours in November, 151 had matched reports. The matching rule selects an airport report within 20 minutes of the target and an SMN report within five minutes of that airport report. Only 95 shared an exact clock minute. Restricting to those 95 gave mean errors of 1.88 mph for the hourly baseline and 1.91 mph for wind and time.

In 149 cases we also had SMN readings ten minutes before and after the chosen mark. A gap is persistent here if it stays at least 2 mph in the same direction at all three marks and both ends of the [reporting precision ranges](reporting.md). Just 34 met that test, including two where SMN was windier. This sensitivity check cannot establish the true measurement error. It also says little about the rest of the hour.

### How the models learned

We kept the [original pair](shared_cell.md), hourly IFS runs and clocks. Four October issues provided 205 matches from 224 training targets. We skipped November 2 and evaluated November 9, 16 and 23 issues over seven days each, with eight hourly starts from 9 AM through 4 PM local. The same autumn winds have appeared in earlier studies. The [winter study](protocol.md) stays separate.

- The wind model uses forecast speed, east and north components, forecast lead and eight hour indicators. The shared point gives both stations the same inputs.
- Each station has 16 compass sectors. Within each, we sample ocean share to 10 km and a terrain horizon angle to 5 km. We subtract each station's average over directions, take airport minus SMN and multiply by forecast speed. This asks whether a direction is unusual for the two sites in different ways.
- The three-direction model averages the two geographic features over the forecast sector and one on either side. The opposite control turns only the geographic lookup by 180°. All five regressions standardize on October rows and use the same ridge penalty of 0.1 with an unpenalized intercept. The comparison also includes a [model trained on three northern stations](shared_cell.md).

Instrument exposure, reporting conventions, observation timing and local terrain can all contribute to the measured gap. The airport lacks comparable gust measurements. These models need paired local history and cannot establish an advantage at a parking spot. We kept them out of the atlas scores and relocation rules.

## How much does a small turn matter at camp?

In the [atlas](operations.md#other-camps-with-the-same-forecast), open a shared forecast comparison and choose an hour. The two bars show how much water the GSHHG map puts upwind of each pin. At 10 km the comparison also gives OpenStreetMap percentages. The adjacent directions test whether the same contrast holds if the forecast is off by one compass step.

We compared the December 31 00 and 12 UTC forecasts for the same three [pairs of camps](peer.md) over January 1–5. Each run contains 120 daytime pair-hours. Both pins must have identical forecasts for every hour, including nights. A strong contrast means at least 75% of samples on ocean at one pin and at most 25% at the other. Over 10 km both maps must agree on which pin has more water.

| Range | Earlier contrasts | Later contrasts | Same side both runs | Later contrasts holding one step either way |
| --- | ---: | ---: | ---: | ---: |
| First 1 km, GSHHG | 27 | 23 | 19 | 0 of 23 |
| Full 10 km, both maps | 15 | 17 | 14 | 8 of 17 |

The first kilometer lost eight contrasts and gained four. Over 10 km one dropped out and three appeared. No strong contrast reversed directly between runs. Yet among all 48 pair and direction combinations, both neighbors preserved only two of five strong 10 km contrasts. In the first kilometer neither of two held. Stability across successive forecasts and sensitivity to a small turn are different questions.

Five of six pins mark approximate areas. The first kilometer has only 12 samples per pin compared with 120 over 10 km. The two runs reuse weather and coastlines. No instruments measured the wind at these camps. A useful next test would cover simultaneous measurements at two parking locations under winds from different directions, including times with no strong map contrast.

## Reproduce the comparisons

The [design](pair_wind_design.md) fixes the two analyses. Public tests and the [figure](pair_wind_chart.py) use synthetic cases and aggregate tables.

```sh
python -S -m unittest discover -s research -p test_pair_wind.py
python -S research/pair_wind_chart.py --verify
node --test research/test_wind.js
```

The full [station replay](pair_wind.py) needs the archived La Paz inputs and NumPy. The [pin replay](pair_pins.py) needs the two original forecast files, fixed roster, shoreline layers and Node. Both verify the inputs before scoring. The save option preserves individual predictions and geographic profiles in ignored local storage. An independent fit using augmented least squares matched all 755 local predictions at the observed hours. Python integer counts matched the JavaScript hour, side, sampled percentages and neighboring directions for every contrast in both pin orders.

```sh
python research/pair_wind.py --verify
python -S research/pair_pins.py --verify
node research/check_peers.js
```

Modified ECMWF IFS via the [Open-Meteo Single Runs API](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We compared paired speeds, fit regressions and sampled shoreline geometry. See the [airport and SMN sources](reporting.md), [terrain and GSHHG credits](exposure.md#data-credits-and-spatial-conventions) and [OpenStreetMap preparation and attribution](shore_pair.md).
