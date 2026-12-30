# Does a wind pick last until the next forecast?

Exploratory plan written after reviewing the [autumn replay](stability.md), December collection times and the current five-day search, before counting adjacent-run agreement across the campsite archive. Use archived campsite forecasts only. Keep station observations, winter outcomes and saved user plans out of the analysis. Agreement between forecasts from the same model cannot establish forecast skill or justify a new rule.

## Enrollment

Fix the 62-location roster from the [beach expansion](gulf.md). Look for every expected 00 and 12 UTC campsite issue from December 17 at 12 UTC through December 29 at 12 UTC, 2026 inclusive. Validate the stored requests, UTC hours, response digests and receipt order. Use only complete triplets of consecutive issues spaced 12 hours apart. Do not jump a missing cycle. Report missing issues and how many of the possible middle issues remain.

At the receipt time of each middle issue, use each of the 32 eligible starts, default scores, either direction and 100 km direct. The primary search is free camps and the next five complete local days. As separate sensitivity checks use all beach fees, and delay departure one day while retaining five full days at the destination. Hold distance at the straight-line value and omit setup time. Do not pool these overlapping searches.

## Comparison

Count watch, stay and move outcomes. For a move, lock the same start, destination, local dates, preferences, model points and distance. Reapply all the move tests to the preceding forecast and separately to the following forecast. The earlier or later run need not rank that drive first. Require complete matching UTC hours at both ends and receipt before the start of the first travel date at both camps. Report unavailable comparisons separately, including those received too late. Do not let the later issue affect selection.

Among comparable moves, tabulate retention at the next issue by whether the preceding forecast also passed. Compare keeping every current pick with a hypothetical requirement for two consecutive passes. Count next-run losses avoided as well as next-run passes forgone. Preserve counts by middle issue and distinct directed drives. Check the planner results against separate hourly scoring and selection in Python. This measures persistence on overlapping weather episodes. It cannot measure wasted trips, false alarms, observed comfort or the value of acting on the forecast.
