# Do the missing approaches change which drives fit?

Stage 132 · 31 December 2026 UTC · Exploratory map study. The
[wind and distance results](wind_distance.md) and earlier national
road studies are known. A live preview also showed an over-limit road.
Fix this comparison before joining the affected trips to road lengths
or calculating distances with approaches.

## Which trips

Primary question from the [wind replay](wind_distance_design.md).
Take the nine openings on four directed routes for which a shorter
entry alone restores the example with 1 mph calmer wind here, 1 mph
windier there, noon setup, and a 25 km detour over rounded-up direct
distance. Retain the same wind limits, direction, sites and dates.
Report counts of cases, directed pairs, and forecast issues. Separately
report each one-sided wind example on its own shorter-drive subset.
Do not sum across examples, filters or setup times.

Secondary question. Repeat for **all** of the original 181 five-day
opening moves at the original forecast limit. Include each of the
three altered-wind examples separately when all tests pass at the
direct distance with 9 AM setup. Keep failure to qualify for a whole
entry separate. Check repeated appearances of one route for differing
limits and conclusions.

## Method fixed before computing

Use both [2026 INEGI road layers](rnc.md). Check the approved local
archive and the original directed lengths. Keep only the same motor
links, turn assumptions, endpoint sets and surface rules. At each end
allow 1 km to a mapped vertex, then repeat at 3 km. For both radii
test the broad motor graph and the restriction on unpaved rural roads
outside the 15 km approach areas. Calculate all eligible trips up to
the atlas's 300 km search radius, including missing results.

Compare the original network minimum, which pays nothing between
the pin and any eligible vertex, with the minimum of the sum of

1. Spherical distance from starting pin to selected road vertex.
2. Directed distance on the same graph.
3. Spherical distance from last road vertex to destination pin.

Re-optimize the choice of both vertices. Use minimum distance to a
matching incident geometry for shared junction IDs. Keep the status
of unmatched pins and disconnected vertices. Treat zero or sub-km
original measurements as unmeasured. Recompute using a second
geometry reader, wider extent and reversed search. Verify agreement
in metres, direction, coverage, monotonicity and original distances.

For a whole-km wind cutoff, compare unrounded metres first. Equal
fits. Report already over, newly over and still within, plus missing,
disconnected and unmeasured counts. Isolate apparent fits caused by
the old display rounding down. Compare the effect of widening the
matching radius before and after adding the gaps. Count cases where
both surface tests exceed the limit at both radii and where even one
test remains unresolved. Compare with the exact atlas rendering rules.
Where a pin marks an area or there is a matching private road report,
count those separately without using them to choose distances.

No turn restrictions, verified entrances, new weather, observed
journeys or travel time estimates. A pin can mark an area and the
line from a road to it may be impossible to drive. This calculation
does not bound a real trip. Keep the test advisory, private locations
and road lengths local, and all winter evaluation outcomes closed.
Publish only grouped diagnostics.
