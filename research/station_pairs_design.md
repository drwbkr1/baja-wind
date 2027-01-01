# What does a daily download add at the two ends of a drive?

**Stage 142 · Retrospective coverage design · January 1, 2027 UTC**

We know the [geographic limits](drive_stations.md), [offline ages](station_age.md), collection times and two current examples with more than an hour between the latest reports. This is an operational replay using report availability only. It cannot test forecast errors, predict campsite wind or identify the better choice.

## Fixed questions

1. Does accepting a daily file advance the latest usable speed timestamp for each station it supplies?
2. Would the new layer give both ends of a route separate nearby stations reporting within six hours of the check? How often are the **latest** observations within five minutes of one another?
3. Could we recover more matches by taking an earlier observation from those same stations without using a later receipt? Check identical timestamps separately.

## Calendar and sources

Use December 16, 2026 through January 1, 2027 inclusive. Start after the first day of complete collection logs. Freeze at January 1, 00:03:41 UTC. Use the first completed collection started on each UTC date, including partial success. Keep dates with no collection blank. Compare the preceding completed layer and the new layer at the **same instant**, when the new check finished. Include no later retry or backfill. These are reconstructed layers. We do not know which file a camper opened.

Check the catalog and location hold. Count accepted daily source files within that run. One airport file can supply six stations. For each unheld station covered by a file, look for a strictly later usable speed timestamp than was available at the prior check. Keep first coverage separate from advancement. Distinguish this timestamp test from the layer's additional quality screen.

Use only station identifiers, locations, report and receipt clocks, stored health flags and the presence of usable speeds. Do not extract wind measurements or score any winter targets. Exclude the location hold throughout. Verify the archived receipts and stop on changed versions or ambiguous revisions. Use the recorded recent flag at each check and require a usable speed within the preceding 24 hours for the station layer. A report exactly 24 hours old at display time is already archived.

## Route and clock checks

Use the [13 directed routes](drive_stations_design.md) that fit all four map tests. Collapse filter repeats, forecast issues and departure dates. Apply every route to every available daily check as a coverage question, independent of trip dates. Use the frozen campsite roster and verify the original nearest assignments and distances. Use unrounded great-circle distances, breaking exact ties by station key. Assign the nearest station in each layer before testing time or distance. Count changes of station separately.

Use 10 km at **both** ends and repeat at 25 and 50 km. Require different groups under the [existing rule](station_screen.md) linking stations within 10 km or on the same IFS point, including chains, across all 33 unheld stations. Do not promote a farther station when the nearest ones share a group. Count each route once per date and count each unordered pair of station IDs once per date within each screen. Also report distinct routes and station pairs over the period.

Require both observations at most six hours old. Test a difference of at most **300 seconds**, then equality to the second. For the archive search, retain the same two stations, receipt cutoff and age limit. Count a match if any pair qualifies. Compare gains and losses against the open previous layer on identical route dates. These intervals are diagnostics, not verified limits for comparing exposure or comfort. Keep the planner unchanged.
