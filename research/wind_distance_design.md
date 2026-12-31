# Could a shorter drive change a wind example?

Stage 131 · 31 December 2026 UTC · Exploratory diagnostic of the
[setup study](setup_wind.md). The existing outcomes and their first
failed tests are known. Fix the distance comparisons below before
running them.

## Sample and controls

Replay the same 2,432 searches. Retain all 181 opening five-day moves
and the same pins, dates, direction, filters, preferences and forecast
receipts. Keep immediate and delayed starts. Check each against the
frozen opening results and recompute from the km/h speed and gust
arrays in Python. Use unrounded scores. Compare the forecast with
each of the same three adverse wind examples separately. Do not
combine their counts or treat overlapping searches as independent.

## Two questions

1. With 9 AM setup, how often is Daytime the first failure even at the
   straight-line distance? Split these failures into gains below the
   fixed 15 points and gains of at least 15 that cannot cover even the
   minimum distance penalty. Separate failures of other tests. Among
   passing cases check for lack of a qualifying whole-kilometre input.
   Only this input check uses nearest-integer rounding, minimum 1 km.
   The penalty always uses at least the unrounded direct distance.
2. At noon, try a hypothetical one-way entry of the direct kilometres
   rounded **up** plus 25 km. Also check 10 and 50 extra km and setup
   at 9 AM and 3 PM. Count which forecasts still justify a move at
   the chosen setup and distance, since only those display the wind
   table. Among these, count passes, failures even at direct distance,
   failures with no qualifying whole entry, and failures where a
   shorter entry alone would work. Count distinct ordered pairs and
   issues for this last group. Split out rows that need a shorter
   drive **and** earlier setup or still fail another test. Report
   all filters together and check them separately.

Verify the last whole kilometre and the next using the actual planner.
Keep the other tests in force, including enough comfortable hours at
the requested setup. The sample permits either direction. Test the
additional five-point backtracking cost separately on synthetic data.

This is a forecast sensitivity analysis. No road network, observed
drives, personal plans, winter outcomes or additional weather calls
enter it. Distances are hypothetical. Publish only grouped counts.
Do not change the relocation rules or infer probabilities.
