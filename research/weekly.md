# Will the earlier forecast help on new travel dates?

**Stage 140 · 31 December 2026 UTC · Enrolled, awaiting the first window**

We froze the experiment for eight Mondays from January 11 through
March 1, 2027. The [earlier comparison](road_history.md) had just
three nonoverlapping five-day windows. This time each week uses fresh
travel dates. The purpose is to learn whether earlier disagreement
would identify a drive that the next forecast no longer supports.

[Protocol](weekly_protocol.md) · [Operations](operations.md#weekly-campsite-study) ·
[Rehearsal table](summary/weekly_rehearsal.csv) ·
[Python exercise](learning.md#140-which-forecasts-arrived-on-time)

## What happens each week?

Imagine comparing camps on Monday morning for Tuesday through Saturday.
The planner finds a move that passes the comfort requirements and fits
at least one road estimate. Before the update exists, the study records
whether the previous forecast supported that drive and whether the 1 mph
example would remove the last fit. On Monday evening the study takes
a second snapshot for the same drive. It also tests delaying departure
one day. These are simulated plans. Nothing is saved to the camper's history.

| UTC clock | Required evidence |
|---|---|
| Sunday 12 forecast | Earlier run available in the Monday opening build and received before the opening run |
| Monday 16 decision | Monday 00 forecast, confirmed atlas and recorded predictions strictly before the decision |
| Tuesday 04 recheck | Monday 12 forecast, received after opening and captured in a confirmed atlas strictly before the recheck |
| March 2 at 04 | Earliest scoring time after all eight rechecks |

At the two deadlines the local times are 8 AM and 8 PM in BC,
9 AM and 9 PM in BCS. These hours are on the same local Monday.
The clocks indicate which forecast a simulated comparison can use.
They do not record when anybody actually saw a forecast.

The primary comparison gives each contributing week equal weight.
For each week, subtract persistence errors from prior road errors and
divide by that week's distinct matched comparisons. A negative average
favors checking the prior forecast. A week with no matched trips has
no rate. Preserve it in the availability report. A missed loss and a
false warning cost one error each. Keep both counts visible.

## December rehearsal

**Six of 13 dates** had all three files by the study deadlines.
Only two did with both checks four hours earlier. Clock choices were
informed by these historical receipt times. This small sample cannot
establish the best hour to open the atlas.

![The 16 and 04 UTC deadlines admitted six sets of three forecast files. Four hours earlier only two sets were available.](summary/weekly_rehearsal.svg)

We used December 18–30 daily openings, including gaps. The original
issue files came from the [fixed archive](gain_hours_design.md). The
rehearsal tests file availability and calculation. Live registration
additionally requires confirmation of the installed atlas and a timely
private study record. Today's repairs or later receipts cannot create
historical participation.

* Four days lacked the opening issue. Two arrived late. Seven usable
  openings produced **896 searches**, including 126 without a qualifying
  alternative, 701 stays and 69 moves.
* Four moves already exceeded every road estimate's wind limit. Of
  65 opening fits, 25 repeated the same forecast, direction and delay
  in both search filters. Four distinct proposals lacked an update.
  Four triggered a wind review.
* The remaining **32 comparisons** covered 12 directed routes. Eleven
  lost the last fit. Persistence missed all 11 losses. Prior road
  disagreement would have caught seven, missed four and added nine
  false alarms. These dates overlap and informed development. None
  count toward the eight prospective weeks.

In the table, `missing` means an opening move lacked complete road
measurements. The two timing columns describe weather file availability.
A blank error count means there was no matched comparison to score.

## Checks and limits

The [Python rules](weekly_rules.py) generate predictions without a
follow-up input. The [capture code](weekly.py) records them only after
the atlas builder verifies the HTML on disk. It stores a digest of
the original weather file and links the capture to that build's
completion record. A second file records the time after the first
write succeeds. A record without that confirmation cannot enter the study.
These are local records using the computer clock. There is no external
timestamp authority.

The [review](weekly_review.py) checks the original weather batches,
recreates the predictions, and requires agreement with an independent
[replay](weekly_review.js) using the fixed
[planner version](https://github.com/drwbkr1/baja-wind/tree/52621b13f9c6048c8d4cdfe9559510100f48bb6d/research).
The roster, road estimates, weather files and individual proposals stay
private. Public synthetic checks exercise calendar boundaries, a late
build, a damaged cache, interrupted recording, changed fee status,
a new candidate, a shifted grid and a simulated final evaluation.

```sh
python -S -m unittest discover -s research -p test_weekly.py
python -S research/weekly_chart.py --verify
```

The full checks need Node for the paired planner replay. With the
original private files, `python -S research/weekly_review.py --rehearse --verify`
also recreates the December table. Inspect current enrollment with
`python -S research/weekly_review.py`.

The study leaves thresholds, alerts and saved choices unchanged. The
outcome is what the next forecast supports under the same assumptions.
It cannot measure actual campsite wind or determine how a trip turned
out. The [station benchmark](protocol.md) has its own calendar, data
and outcome lock.

Fuente: INEGI, Red Nacional de Caminos 2026. [Source details](rnc.md#sources-and-checks).
Baja Wind calculations use modified ECMWF IFS forecasts via
[Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
