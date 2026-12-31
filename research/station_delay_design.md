# Did later downloads fill the three-day gap?

Stage 134 · December 31, 2026 UTC · Exploratory follow-up. The
[earlier study](drive_stations.md) found 24 missing opportunities on
December 17–19 at the reference shared by three routes. It found no
such gaps at the comparison station. The receipt inventory has 30
files for the two stations combined. Fix the following checks before
examining how those files cover the missing hours.

Use the two destination references from the [seven routes with only
one nearby station](drive_stations_field.md). Keep their original
grouping by whether the camp and station used the same forecast
point. Compare the 120 local daytime opportunities per station over
December 1–5, 8–12 and 15–19. The three missing days at the same-point
reference are the primary sample. Report all other slots separately
including those at the second reference. Count each station once,
regardless of the number of proposals.

Keep the original cutoff strictly before December 21 at 00 UTC.
Repeat with the daily downloads received before December 22, 24,
27 and 31 at 00 UTC and December 31 at 21 UTC. Use the stored receipt
times, never the date in a filename as a proxy for availability.
Check all source hashes and station identities. Restrict interpretation
of every observation to the original daytime hours ending before
enrollment. Filter by timestamp before reading weather fields. Use
only the presence of a speed and agreement among copies. Never
compare values against a forecast, inspect winter targets, or open
a reserved station's reports.

Use the [original rules](meter_networks_design.md) for latest copies,
conflicts, multiple timestamps, missing speed and ties within five
minutes of the SMN preset at minute 40. Separate missing timestamps
from invalid or off-minute reports. Count new matches, losses and
changes of selected minute relative to the frozen study. Count raw
report minutes and distinct matched days. A day passes with six
matches and a block needs every day. Keep the earlier results fixed
even if all missing observations later appear.

For the missing days, count successful downloads and failed station
requests by UTC date from December 17 through December 21. Check
whether any response actually contained the affected hours. Distinguish
a late recovery from an outstanding gap as of the last cutoff. Without
independent evidence, neither outcome can establish whether the
instrument, reporting pipeline, internet connection or collector was
responsible. Keep individual reports, stations, URLs, coordinates and
trip details private. Publish grouped coverage counts only.
