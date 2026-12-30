# How precise is a calm afternoon five days away?

**Use the five-day outlook to compare camps. Recheck the timing of an outing closer to the day.** In the December replay, about a third of daytime values in five-day stays fell between scheduled model steps. With seven days that rose to nearly half. A different way of filling those hours changed some calm stretches and a few decisions about driving.

The atlas now marks forecast steps with open circles on dates that include coarser forecasts. In the hourly table, **≈** marks an estimate between steps. Select the hour to see the spacing. The atlas still uses the provider’s values for every score.

![Two possible gust estimates at 1 PM, one on each side of the threshold for a score of 80.](summary/steps.svg)

## Would a different curve change the trip?

We replayed the next five and seven full local days for 32 starting camps on each of 16 complete issues. At receipt we searched for free camps in either direction within 100 km direct. The comparison used the original scores and travel rules, without an arrival time. The [design](step_design.md) fixed these choices before counting changes. The [original archive](repeat_design.md) has nine missing runs out of 25 scheduled. We left them missing.

We tried two alternatives. First we joined the gust values at adjacent model steps with a straight line. Then we also used straight lines for the two horizontal components of wind, reconstructed from speed and direction. The second method allows winds from opposite directions to cancel. Both kept the supplied values at every scheduled step. These are sensitivity tests. Neither alternative is used in the atlas.

| Stay | Daytime samples between steps | Original stay / watch / move | Moves added | Moves lost | Changed longest stretch |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 days | 6,048 / 18,560 | 359 / 128 / 25 | 1 | 2 | 91 / 2,320 dates |
| 7 days | 12,096 / 25,984 | 355 / 128 / 29 | 2 | 3 | 260 / 3,248 dates |

The table uses the second alternative. **Gust changes alone** changed the longest stretch on 15 five-day and 54 seven-day date comparisons and left all decisions intact. The longest stretch is the earliest longest run of daytime scores of at least 80. A change can shift its start, end or both. With both fields changed, 127 five-day hours crossed into the comfortable range and 28 fell out. For seven days the counts were 349 and 39.

Each horizon has 512 starts, including 128 watches without a comparable camp. A follow-up count found that the eight changes involved just **three directed drives across four issues**. Every change was between stay and move. None replaced one move with a different destination. The horizons share dates, places and weather. A decision can be sensitive to small changes even if the overall move count looks similar. These replays cannot tell us which choice would have been better in the field.

The [counts by issue](summary/step_choices.csv) separate the gust-only comparison (`gust`) and both fields (`vector`). Decisions count starting camps. Date and hour comparisons count each eligible forecast point and local clock once per issue, giving 29 combinations on each run. Original counts repeat across methods. Keep the two horizons separate.

## Is the reported spacing visible in the data?

[Open-Meteo](https://open-meteo.com/en/docs/ecmwf-api) gives hourly IFS steps through lead 90, three-hour steps through 144 and six-hour steps afterward. The clock starts at initialization. The return time of a download and the time zone on the travel device do not set that clock.

We examined Open-Meteo revision `cb8253f` from December 28, 2026. Its [forecast controller](https://github.com/open-meteo/open-meteo/blob/cb8253f6b00bbf22edcbca460421ab85a434cae3/Sources/App/Controllers/ForecastapiController.swift#L1332-L1333) maps `ecmwf_ifs` to the [ECPDS schedule](https://github.com/open-meteo/open-meteo/blob/cb8253f6b00bbf22edcbca460421ab85a434cae3/Sources/App/EcmwfEcpds/EcmwfEcpdsDomain.swift#L12-L18). That reader uses [10fg](https://github.com/open-meteo/open-meteo/blob/cb8253f6b00bbf22edcbca460421ab85a434cae3/Sources/App/EcmwfEcpds/EcmwfEcpdsVariable.swift#L395-L396) for gusts and specifies [cubic Hermite interpolation](https://github.com/open-meteo/open-meteo/blob/cb8253f6b00bbf22edcbca460421ab85a434cae3/Sources/App/EcmwfEcpds/EcmwfEcpdsVariable.swift#L121-L124). [ECMWF](https://codes.ecmwf.int/grib/param-db/49) describes the gust maximum since the last post-processing step. We lack the original GRIB time ranges and deployed version for each [Single Runs](https://open-meteo.com/en/docs/single-runs-api) response. This evidence supports labeling steps. It cannot assign the same [gust interval](gust_timing.md) to every value.

We reconstructed intermediate gusts from four equally spaced points, using [centered slopes](https://github.com/open-meteo/open-meteo/blob/cb8253f6b00bbf22edcbca460421ab85a434cae3/Sources/App/Helper/InterpolationInplace.swift#L174-L232). For comparison, we deliberately hid hours of the initial hourly forecast at the same spacing. All errors below are mean absolute differences from the returned series in km/h. No station observations enter this test.

| Spacing | Leads used as inputs | Intermediate values | Straight line | Cubic curve | Cubic within 0.5 km/h |
| --- | --- | ---: | ---: | ---: | ---: |
| 3 hours | 6–90, deliberately thinned | 42,432 | 1.886 | 1.759 | 23.9% |
| 3 hours | 90–144 | 26,112 | 0.581 | 0.031 | 100% |
| 6 hours | 6–90, deliberately thinned | 48,960 | 3.785 | 3.664 | 10.9% |
| 6 hours | 144–210 | 36,720 | 0.893 | 0.031 | 100% |

The close reconstruction at longer leads is consistent with interpolation. Early and late hours can have different weather variability. The result cannot establish forecast skill or identify the deployed code. We included each of 51 forecast points once per issue. Each section omits its first and last gap so the cubic always has four inputs. The [spacing table](summary/step_spacing.csv) also gives the fraction outside the two bracketing gust values. A smooth curve can go above or below both.

## Reproduce and inspect

- [Python exercise](learning.md#100-how-can-a-curve-change-a-comfort-score) and [synthetic tests](test_step_study.py) work without the archive. Run `python -S -m unittest discover -s research -p test_step_study.py` and `node --test research/test_wind.js`.
- With Node and the private archive, run `python -S research/step_study.py --verify`. The [Python replay](step_study.py) verifies original requests and hashes, reconstructs dates and checks both the candidate order and final recommendations from the [JavaScript replay](step_study.js). Use `--csv spacing` or `--csv choices` for individual tables. Add `--save` to retain a local report under `data/experiments/steps-v1`.
- A separate reading of the original JSON used integer tenths of km/h for the spacing check and complex vectors for the decision check. It caught a floating-point discrepancy at exactly 0.5 km/h. The final spacing calculation uses exact fractions, including equality. Local reports with `exact_spacing` set to true supersede the development counts. The independent check reproduced all final rows.

Modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The figure uses invented values. Campsite records, source responses and individual decisions remain private.
