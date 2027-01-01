# Would the next forecast still allow the same outing?

**Stage 167 · January 1, 2027 UTC · Retrospective comparison design**

A date can still count after a wind update even when none of its original starts work. The [earlier station exercise](start_update.md) found small, week-dependent differences when revisiting two-hour choices. We know the [December outing counts](outing_days.md) and have already used the underlying forecasts. This is a descriptive check of agreement between forecasts. No travel records, observed winds, held-out outcomes or new model downloads enter the analysis.

## Selection

Reproduce the 640 December five-day searches at 32 starting camps over 20 complete issues on the same 29-issue schedule. Use only the same 33 leading moves, all of which qualified for noon setup. Fix each drive, both weather points, all dates, the default comfort model and noon on the first date at the destination. Verify the prior outing table before following the selections. Leave out watches and stays. Repeat with the earliest issue for each starting camp and local start date, selected before looking at the next forecast. As an additional check keep the first forecast per ordered model-cell pair and local start date among the 33 moves, breaking same-issue ties in stable campsite ID order.

Use only the next scheduled 12-hour update. Count end of archive, missing issue, changed cells, late receipt, wind warning and usable separately. The earlier of the two 9 AM clocks on the first date is the last eligible receipt, inclusive. Check both sets of local hours against their UTC timestamps and the actual receipt times. Reuse the archive warning test for the fixed destination. A warning takes priority in the app and is excluded from timing results. Distinguish updates before midnight at both camps from updates received that morning. Report distinct original runs, start dates, routes, destinations and ordered pairs of cells among usable checks. No substitution of later updates.

## Outcomes

Primary comparison uses three consecutive hours, at the destination. Also report two and four. Include all local starts on the hour that fit before 5 PM, from noon on the first day away and 9 AM thereafter. Every score must reach 80 before rounding. Each issue supplies its own set of starts for each date.

Classify each date once. The original earliest start still works, a later original start still works, the two sets are disjoint but nonempty, all opportunities disappeared, newly available, or neither issue has an opportunity. The earliest start is an example fixed before the update. We do not know which time a camper would choose. Report how many dates offered a slot originally, how many did so again and how many share any start. Count whole drives where the destination offers at least one outing day originally and every original outing date keeps a start in common. Compare the number of drives whose destination day count stays equal despite losses of original dates or all original starts on a date.

Use Python to enumerate qualifying starts from raw archived wind and gusts, independently checking the saved plan and its next-issue review in JavaScript. For live reviews apply the same setup and first remaining whole hour to both columns. A trial alone cannot establish a forecast update. No scoring, planning, saved plan, collection or winter evaluation changes. Publish aggregate counts only. Repeated dates and locations are dependent. Agreement between forecasts cannot establish accuracy.
