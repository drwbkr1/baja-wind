# What does a 2 AM gust forecast mean?

**Tap the forecast hour to see the chart.** If the highest gust value overnight appears at 2 AM, the atlas now shows **2 AM forecast**. We previously assigned it an 11 PM–2 AM interval. A check of the saved campsite forecasts showed that a fixed three-hour interval gives a misleading impression of precision.

## Why the interval matters

Imagine three successive forecasts of 18, 26 and 22 mph. Could each number be the highest gust over the preceding three hours?

![Three overlapping intervals. The intervals ending at 1 AM and 3 AM together cover every part of the interval ending at 2 AM.](summary/gust_clock.svg)

For the middle value to reach 26 mph, at least one neighbor must reach 26 mph too. The same reasoning applies if the provider rounds every value the same way. A strict peak rules out interpreting all three values as exact rolling three-hour maxima of one series. Other triples can pass this test even when the interval is different.

The documentation leaves room for confusion. [Open-Meteo’s ECMWF page](https://open-meteo.com/en/docs/ecmwf-api) describes a preceding three-hour maximum. The [Single Runs endpoint](https://open-meteo.com/en/docs/single-runs-api) uses parameters from the [general forecast API](https://open-meteo.com/en/docs), which describes a preceding-hour maximum. [ECMWF parameter 49](https://codes.ecmwf.int/grib/param-db/?id=49) describes a maximum since the previous post-processing step. A three-second gust definition describes the wind measurement itself. It does not establish how much time each API value summarizes.

## What the saved forecasts showed

The December 30 12 UTC issue prompted the check. We then applied the [written design](gust_design.md) to the earlier [December archive](repeat_design.md). Of 25 scheduled issues, 16 had complete campsite files. Nine missing runs have blank counts in the [issue table](summary/gust_timing.csv). We did not replace them with later downloads.

| Comparison | Values checked | Higher than both neighbors | At least 1 mph above both |
| --- | ---: | ---: | ---: |
| All interior forecast hours, leads 4–89 | 70,176 | 6,380 | 618 |
| Peak selected by the overnight shortcut at receipt | 816 | 169 | 18 |

Every one of 51 model points had a strict peak in every available issue. We counted each point once per run even if several camps shared it. The first comparison stays inside the initial hourly part of the forecast. The night check uses the camp clock and both neighboring values, even when one falls outside the selected night. It picks the first maximum. In **89 of 816** checks, two or more hours tied at the original precision. Equal maxima can be separated by other hours.

The overnight row describes the forecast that a camper could have opened when each file finished downloading. These replays reuse points, hours and weather systems. A peak can appear in both rows. The counts measure compatibility with a timing assumption, without testing forecast accuracy, the number of real gusts, or the value of a drive.

## What changes in the atlas

The [camp shortcut](operations.md#wind-at-the-current-camp) still selects the same timestamp and wind value. It identifies the first tied hour when appropriate. The original forecast series, scores and saved decisions are unchanged. The [earlier study of wind before arrival](early_wind.md) compared labeled samples, so its counts still reproduce. Its original timing assumption is superseded here.

We have not established that a one-hour interval holds either. Interpolation or other processing can affect the result. Before comparing gusts with instruments, verify the exact single-run field and processing for each forecast horizon, then match the station averaging period, interval and clock. The [winter study](protocol.md) uses sustained speed.

## Reproduce the check

- [Try the Python exercise](learning.md#99-can-a-peak-stand-alone) with the public example and table. Run `python -S -m unittest discover -s research -p test_gust_timing.py` for synthetic checks.
- With the private December archive and Node, run `python -S research/gust_timing.py --verify`. The [script](gust_timing.py) checks the frozen file manifest and original responses, then compares the [atlas selection](check_camp_hours.js) against a separate calculation for all 992 camp and issue combinations. Add `--save` to keep a local record under `data/experiments/gust-timing-v1`. The command makes no network requests.
- We independently read the original JSON in tenths of km/h and reproduced each row, including the clock boundaries and ties. The mile-per-hour margin is 1.609344 km/h, so a reported difference of 1.6 km/h falls short.

Modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The figure uses invented values. Only grouped results are public.
