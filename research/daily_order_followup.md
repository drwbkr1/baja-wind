# How much of the corrected ranking depends on the weather week?

**Stage 149 · Post hoc check · January 1, 2027 UTC**

The [daily comparison](daily_order_design.md) returned 72 correct orders with the October station corrections, 65 for a fixed October preference and 58 for the uncorrected Tuesday forecast on 96 eligible pair-days. Check those differences before interpreting them. The earlier [week comparison](week_match.md) suggests a strong local preference could matter without any day-specific weather signal.

1. Compare the corrected Tuesday choice directly with both raw Tuesday and the static October preference. Report fixes and losses, hit counts, gap error and excess speed. Remove one pair, station or week at a time. Show pair and sector totals. Use the primary observation rule. Do not revise the corrections, exposure rules, coverage criteria or thresholds.
2. Reassign all five Tuesday forecasts jointly across the five target weeks with no week correctly dated. Use the same assignment for every pair. Keep the date within a week, hour, station, October history and chosen evaluation days fixed. Preserve forecasts even for weeks with missing measurements at their original dates. Compare correctly dated hit counts and mean excess speed with the average over all 44 assignments. Show each pair and sector, then repeat after omitting each week from both sides, with nine assignments per omission. The static choice must be identical under reassignment.
3. Use the negative control for interpretation only. The reassigned forecasts can come from later dates. These are dependent comparisons, not predictions for deployment, repeated experiments or a significance test. The results apply only at the same stations and on reused historical weather.
