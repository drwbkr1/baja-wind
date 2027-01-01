# Does the five-hour gain survive the next forecast?

**Stage 155 · January 1, 2027 UTC · Retrospective forecast audit**

We know the [map comparison](map_drive.md) and earlier results for [leading moves](drive_changes.md). We have seen the live preview for the last forecast. Specify these groups, follow-up rules and diagnostic comparisons before counting retention for this set of cards. This is exploratory. No station observations, private plans or prospective outcomes enter it.

## Opening selection

Reproduce all six rows of the [map audit](summary/map_drive.csv) with the same receipt and roster checks. Use only the five-day Daytime search starting tomorrow, the three nearby cards, the free preview within 100 km direct, either direction and default comfort. Keep the 168 higher, comparable cards gaining at least five comfortable hours with noon setup. Check the 38 passing the full wind decision against the 130 failing another test. Count all eligible alternatives, even if several cards come from one search. Include no road estimate or reranking at follow-up.

## Follow-up

Use only the next scheduled IFS initialization 12 hours later. Record the end of the calendar separately from a missing receipt. Require unchanged forecast cells, the same local dates and matching hourly starts, with the next receipt by 9 AM on the first travel date at both ends. Keep later receipts out of the primary outcome. Check all eight daytime slots on each of the five dates for both camps, even when setup excludes some. Count a comfortable slot at 80 before rounding. Subtract all qualifying hours at home from those at the destination after removing only the hours before noon on the first day. Include every measurable revision, even a worsening one. Never shift the trip because a forecast arrives after midnight.

Primary outcome is still gaining at least five hours. Also count gains of one through four, ties and losses, and report the median opening and revised gain on measured cards. Distinguish updates received before both local midnights from updates on the drive date. Recheck the complete move tests only in the first group. Verify the forecast clocks and gains in JavaScript and independently using UTC indices in Python. Stop on disagreements.

## Comparators and limits

1. Report each opening group's retention alongside the hours-only rule accepting all 168. Bound retention over each complete opening group by counting all unmeasured cases first as failures and then as successes.
2. For a simple selection benchmark, take the same number of cards per original forecast as passed the planner, ranked by opening net hours, then shorter direct distance, then origin and destination IDs. Select before checking update availability. Count overlaps, cards unique to each method and their retention. This controls forecast mix and selection size. It is a diagnostic using the planner's quota, not a deployable rule.
3. Count distinct directed trips, ordered model-cell pairs, initializations and first local dates. Within each opening group repeat the comparison using only the earliest proposal per ordered cell pair and travel start date, breaking simultaneous ties by shorter direct distance then IDs. Select before looking up follow-up. Report the range of measured rates when dropping one start date at a time. Five-day windows still overlap.
4. Stratify by the initial hour advantage (5–7, 8–11 and 12 or more). Count common support at the same forecast initialization and exact opening gain. Within shared strata weight each group's retention by the smaller group count in that stratum. Report absent support explicitly. No confidence intervals assuming independent cards, causal claims, changes to the policy or claims of actual wind accuracy.

Publish aggregate counts only. Freeze the selection and outcome definition even if follow-up is sparse.
