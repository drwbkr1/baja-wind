# Can we measure the benefit at both camps?

Stage 133 · 31 December 2026 UTC · Exploratory feasibility study.
Freeze these choices before joining stations to the [road
replay](road_gaps_design.md). Its results, the [station timing
study](meter_networks.md) and a live example with two distant
references are already known.

## Which decisions

Replay the original 181 five-day proposals. Take the 139 that fit
the original whole-kilometre cutoff on **all four** tests with both
approaches included. Keep the 42 others as a separate comparison.
Prioritize the subset of the 139 that would lose that result with
wind and gusts 1 mph calmer here and 1 mph stronger there. Include
failure of the wind tests at 9 AM setup and exceeding any revised
road limit. This tests sensitivity to a fixed example. Keep the
departure, sites and dates frozen. Do not estimate the probability
of that change or assume a driver reaches camp by 9 AM.

Report proposals, unique directed routes, unordered pairs, distinct
pins, forecast issues and area pins. Retain both filter entries but
also count unique route, issue and date combinations. Count a route
once for spatial coverage. Check for changes of model point or
station assignment across issues. Overlapping dates, common forecast
points and shared endpoints preclude interpreting repeats as fresh
evidence.

## Distance and exposure

Use the frozen station catalog with the held identity removed (33).
Check positions against their source catalogs. Use only geographic
metadata for the wider inventory. Separately use the 18 stations
in the December timing study. Match unrounded great-circle kilometres
to the nearest in each inventory, breaking exact ties by identifier,
before checking timing or exposure. Use the station forecast for
the same initialization as the camps, with receipts frozen before
21 UTC December 31. Check exact returned model points at both ends
and between camps. Leave missing grid comparisons unresolved.

Count routes with neither, one and both pins within **10 km** of a
station. Repeat at 25 and 50 km and with no limit. Check whether
the two references are in separate groups under the [existing
rule](station_screen.md) joining neighbors within 10 km or sharing
a forecast point, transitively across the full inventory. Also test
every possible assignment for a geographic upper bound, with and
without requiring each station to share its camp's forecast point.
Count how often one on-site instrument could fill the missing end
when just one end has a nearby station. A second measurement must
be simultaneous. One meter moving with a van cannot cover both ends.

For each of the 40 local daytime hours per endpoint, reuse the
[shoreline sampling](exposure.md) at the camp and its nearest
station, with the **same** incoming forecast bearing at both.
Use the nearest of 16 sectors and three rays sampled at 250 m
intervals through 10 km. Exclude calm or missing bearings from this
test. Flag opposing water fractions of at least 75% against at most
25% in either direction. Report flagged hours, routes with any flag
and routes flagged on at least eight hours within a single five-day
endpoint forecast. Keep missing hours separate. Even unflagged pairs may differ in exposure,
sensor height and averaging interval.

## Could two reports coincide?

Use the same 91 pre-enrollment receipts and three five-day blocks
as the [December timing study](meter_networks_design.md). Check the
18-station assignment only. Use common UTC hours within 9 AM through
4 PM local starts at **both camps**. Keep all scheduled opportunities.
Use the preset per network, reject tied or invalid nearest minutes
without fallback, then require the selected reports within five printed
minutes of one another. Repeat with exact printed minutes and separately
test whether any usable minute in that hour coincides, ignoring the
presets. Count a block when at least six hours match on **every** day.
Tabulate per distinct route and require distinct station groups.
Also count distinct unordered station pairs to reveal reuse.

These are historical reporting opportunities on a standardized
calendar, never observations substituted for trip dates. Check how
many actual five-day windows lie entirely before the observation
cutoff. No observed wind magnitudes, model errors, held-out outcomes,
reserved station reports, new requests or calibration enter the
comparison. Keep the private links local. Publish grouped counts
only. No changes to scoring, saved decisions or warnings.
