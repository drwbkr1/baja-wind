# Would two strong days justify the drive?

December 30, 2026 UTC. Exploratory follow-up. A live five-day preview said to stay despite 17 additional forecast hours after a noon setup. Only two days gained at least ten Daytime points. Define the comparison before tallying the archive. The motivating issue is included. Separate its two December 30 runs from the [earlier archive](repeat_design.md) in the report. Many inputs have appeared in previous work.

## Decisions

Use the same 62-location roster, 32 eligible starting camps and archived IFS forecasts from December 17 at 12 UTC to December 30 at 12 UTC. Audit the 27 slots at 12-hour intervals, keeping gaps. No station readings, saved plans or field pins. Start each search at receipt. Choose five full local dates starting tomorrow, default comfort, free alternatives, either direction, both coasts, no waiting and no road information. Keep the 100 km direct radius as primary and repeat at 200 km separately. Do not combine the searches. Use unrounded scores. Independently reconstruct eligibility, ranking, daily differences and all reasons to stay in Python and reconcile with the application.

Count moves, stays with an alternative and searches without a comparison. Within stays, record the leading alternative's first failed check in planner order. How often does that alternative offer at least five extra hours at 80+ even after a noon setup? How often is the three-day rule its only miss? These describe what a camper sees before entering travel details.

## One change only

On each **stay**, keep all other rules and ordering fixed. Check every eligible alternative, allowing two days instead of three to gain at least ten Daytime points. Take the highest ranked qualifying drive. Count new drives, distinct directed pairs and issues. Track whether the selected alternative led the original comparison. Count those retaining five extra hours after a noon setup by subtracting the destination's eligible first-day hours before noon. Do not replace a drive that fails setup. Give the same setup check to the original move group as a reference. Record the sum of forecast hour differences including any losses.

## Subsequent issue

For both sets of drives freeze the pair and all five dates before follow-up. Use only the next 12-hour initialization with unchanged forecast points and a receipt after the first but before the first date begins at either camp. Keep missing, late and outside-archive cases separate. Count follow-ups passing the original wind checks, those passing the two-day variant, those retaining at least five hours after noon, and those losing hours versus staying. Report matched hour totals at both issues and both combined tests with noon setup. No re-selection. Treat each issue and starting point as one simulated choice. Overlapping dates and reused forecast points are dependent. A later forecast measures stability only. This exercise cannot validate actual winds, assess road feasibility, measure traveler behavior or establish a better threshold. Leave the planner rules unchanged.
