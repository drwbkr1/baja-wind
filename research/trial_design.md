# Is it the drive or the updated wind?

**Exploratory comparison, December 15, 2026 UTC.** This uses the [drive study](drive_study.md) inputs again. Its original move and detour counts, some next-issue results and the December example of a tight distance cutoff are known. Fix the following joint comparisons before tabulating them. No new holdout or accuracy claim.

Use the original 23 reviewed camps and eight autumn weeks. For each Monday 00 UTC issue, simulate opening ten hours later. Save the wind pick under the atlas defaults for the next three full dates with free alternatives within 100 km. Include all opening moves, even those that would immediately fail the travel test. Retain the 200 km radius and the Tuesday–Thursday openings as separate sensitivity checks.

Keep the exact camps and dates. Compare four cases for each original move.

1. Original issue and original travel assumptions. Use the straight-line distance and the full first day.
2. Same issue with an estimated road distance and setup time.
3. Next issue (12 hours later) with the original travel assumptions.
4. Next issue with the same estimated road distance and setup time as case 2.

For cases 1 and 3 count a conditional move as passing if early setup would suffice. Count how often case 3 depends on setup. In cases 2 and 4 add 50 km to the straight-line distance rounded up and assume noon setup at the destination. Repeat with zero and 100 added kilometres at noon, and 50 added kilometres at 3 PM. These are scenarios, not inferred routes.

Check every case against a separate calculation from the original hourly winds. Use all eligibility, time, preference, scoring and travel rules. No reranking after the first decision. An alert takes priority in the app. Retain the comparison as a research calculation when a warning blocks an interactive test and count such warnings explicitly. Test that the stored plan remains unchanged.

For cases that fail in case 4, separate those that also fail with travel details alone, those that also fail with the update alone, those that fail with either alone and those that require both changes. Keep these four categories disjoint. Count cases restored by a weather update after failing case 2. Count opposite-coast openings, joint failures among them, and distinct ordered pairs of forecast points per week. Separate the loss of comfortable hours from the Daytime distance test. Preserve weeks with zero moves.

Report weekly counts only. Camps and weeks can share points, weather and dates. Avoid confidence claims or tuning a recommendation rule. Do not use observed or winter outcomes. No saved user trips, new requests or actual driving records enter the analysis.
