# Do the meter minutes carry over to December?

Retrospective follow-up, 31 December 2026. The November results,
current station statuses, network identities and last report minutes
were known when choosing this question. Set the rules below before
tabulating December comparisons. Do not fit a new minute on December
reports, score any forecast, or inspect winter benchmark targets.

## Data and clocks

Use all six original IEM airports, the six original core SMN stations
and all six SEMAR stations in the same catalog. These are separate
networks with six equally weighted stations each. No extra SMN sites,
held identities, reserved locations, personal readings or campsite
positions enter this analysis.

Use only the 91 original daily receipts for these sources from December
14 through December 20, 2026, strictly before December 21 at 00 UTC.
Freeze their keys, dates, request URLs, payload digests and metadata
and check each body. Accept revisions only by their actual receipt
time. Use the latest copy of each timestamp, reject conflicting copies
at that receipt, and exclude any timestamp first seen before it occurred.
Reject multiple distinct timestamps in the same printed minute. Treat
a valid zero as present. A speed field is needed, but no comparison
uses its magnitude. A missing report does not imply the instrument
was silent.

Use the first three Tuesday through Saturday blocks after November
30 (December 1–5, 8–12 and 15–19), eight starts from 9 AM through 4 PM
local. Use UTC−8 for the northern state and UTC−7 for the southern
state. Check the atlas clock including the northern last hour on the
next UTC date. Each station contributes 120 opportunities even when
data are missing. Report by station, network and week. Keep the
overlap with the historical archive clear. The last receipt cutoff may
truncate evidence. These are coverage checks on different dates,
not independent sites or tests of forecast accuracy.

## Two possible times

Reuse the [pilot clock rules](meter_clock_design.md) at :40 and :45.
Only within the same hour, find the closest printed minute, counting
five minutes as within range. Reject a tied or invalid nearest minute
without fallback. Partition losses into outside, equidistant, ambiguous
and missing speed. Count exact minutes and matches stable to integer
tap shifts from −2 through +2, requiring the same station report at
each shift. Tabulate the paired changes when switching from :45 to :40.
As a stricter check, require a separation of at most four printed
minutes, allowing for unknown seconds within the minute.

Compare two uniform schedules to a preset of :40 for SMN and :45 for
IEM and SEMAR. This tests whether avoiding the midpoint of a ten-minute
cadence helps coverage. The primary measure is a unique usable match
within five printed minutes. Show exact, stricter and stable matches
separately even where they favor a different choice. Do not generalize
a network pattern to every station or equate nearby times with comparable
measurements. Keep the actual tap, original average, saved check-in,
wind forecast and trip decision separate from any timing suggestion.
