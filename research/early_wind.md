# What could we miss by reading the daytime summary?

A camper selects the saved destination a day early. The plan still checks the starting camp, and the destination's daytime summary stops at 4 PM. We asked what the camper could find by looking through the following morning. All of those forecasts were already in the hourly chart.

In the all-fee search, **7 of 12** distinct windows had two consecutive scores below 80 in the five daytime samples. Following the forecast through 8 AM found **9 of 12**, including two windows the daytime test missed. In the free search the corresponding counts were **2 of 5** and **3 of 5**. A pair can straddle 4 PM and 5 PM.

| Search | Distinct windows | Pair by 4 PM | Pair by 8 AM next day | Additional windows with a pair | Higher peak gust after 4 PM |
| --- | ---: | ---: | ---: | ---: | ---: |
| Free | 5 | 2 | 3 | 1 | 1 |
| All fees | 12 | 7 | 9 | 2 | 3 |

The columns describe overlapping events. A higher gust need not produce a pair of low scores. The time shown identifies a forecast sample. A [later check](gust_timing.md) overturned the three-hour interpretation in the original design. The counts use the same forecast samples and are unchanged.

## Which comparisons contributed?

We used 16 original files from 25 scheduled issues in the fixed December archive. On December 22–25 and 28 neither state had a usable issue at the evening decision time. This removes 160 starting scenarios per search. Treating them as stays would understate how often the comparison was unavailable.

| Search | Planned starts | No usable forecast | Stay | Watch | Move | Move without follow-up |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Free | 352 | 160 | 132 | 48 | 12 | 0 |
| All fees | 352 | 160 | 168 | 0 | 24 | 0 |

For each move, select the destination at noon there on the next date. Its scheduled checks begin at 9 AM the following day. Compare the first five local samples with the full 21 samples ending at 8 AM. Count the same forecast cell, issue and UTC window once within each search. The two searches overlap, so keep them separate. Even distinct windows can share weather.

This is a small, exploratory test of what a display makes visible. We used previously studied forecasts, hypothetical selections and default preferences. We have no observations of arrival, comfort, wind at the van or the result of a drive here. The display gives the [current forecast](operations.md#wind-before-saved-checks) without creating a new warning threshold.

## Reproduction

The [design](early_wind_design.md) fixes the times, exclusions and comparison. The [archive reader](repeat_study.py) checks the private roster, file manifest, forecasts and receipts. The [JavaScript replay](early_wind.js) uses the atlas planner and daytime display. The [Python check](early_wind.py) reconstructs issue eligibility, local clocks, wind, gusts, scores and pair times from the hourly series for the moves returned by the planner. The two implementations must agree on the peak and first pair, including timestamps.

With the original private archive, run `python research/early_wind.py --verify` from the repository root with Node available. The command checks the design digest and reproduces the [aggregate CSV](summary/early_wind.csv). The private input and per-camp output travel through local pipes. Only totals are printed.

Without the archive, run `python -m unittest discover -s research -p test_early_wind.py` and `node --test research/test_review.js` for synthetic cases, or try the [short Python exercise](learning.md#88-what-happens-after-4-pm).
