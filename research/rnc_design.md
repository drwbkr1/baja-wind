# Does a move depend on unpaved roads?

Exploratory check specified after seeing the [empty-search replay](offers.md), the OpenStreetMap (OSM) comparisons and the source schema. The motivating case was about 128 km direct, with a 235 km Daytime cutoff, a permissive OSM result just below it and no connection in the stricter OSM test. We have yet to calculate distances in the 2026 Red Nacional de Caminos (RNC). We have no measured drives or verified entrances here. This checks sensitivity to the map and assumptions, without evaluating actual travel time or forecast accuracy.

## Fixed sample and comparison

Reproduce all 630 searches in the single 15 December 2026 12 UTC issue and recover the same 49 initially qualifying offers across seven directed pairs. Each offer is the leading alternative for one changed setting, before travel. Keep the original choices, dates, wind estimates and direction settings fixed. Report the next five days on their own as well as all 21 overlapping windows. Split by a wider radius versus a change of scope at 100 km. Also count distinct directed pairs. Windows and the two offers from a search can overlap.

For every offer, recompute the largest whole road distance still meeting the Daytime gain test. Compare with the existing OSM shortcut and directed screens separately. Keep their original rounding and missing values. For each RNC graph, sum the source lengths in metres and round **down** to whole kilometres before testing for strict excess over that same cutoff. Keep endpoint and network gaps unavailable. Never substitute zero for missing data or select a new camp. The primary contrast is a finite result at or below the cutoff on the motor network and a finite result over it without long unpaved connections. Report loss of connectivity separately. Count changes to a more limited interpretation of the positive wind signal, not real-world failed trips.

## Network scenarios

Use INEGI's 2026 national GeoPackage, road lines in the northern study box from 119°W to 112°W and 27°N to 34°N, including lines touching the box. No ferry edges. Use source junction identifiers. Intersecting lines with different identifiers stay separate. A shortest distance means only the minimum on the retained graph. Check sensitivity to the study extent and actual units against geometry. The graphs intentionally omit turn restrictions, grade, weather and road condition changes. No result supplies directions or evidence of permission.

1. **Motor**. Use enabled, operating links with one-way travel in the digitized direction and two-way travel in both directions. Exclude private administration, private streets, walkways, pedestrian links, trails and emergency braking ramps. Allow unpaved roads. This broad comparison can include difficult or restricted roads.
2. **Local unpaved only**. Start from motor. On rural road and highway links require a paved classification, except for whole links with every vertex within 15 km of one of the two pins. This scenario allows short unpaved approaches. It is an assumed radius, not a measured or user-selected limit. A link straddling the boundary can be excluded even if part is local.
3. **No unpaved approaches**. Remove that exception. Both surface scenarios still allow urban and connector links where pavement classification need not apply. Neither establishes continuous pavement.

For each scenario allow free start and finish at any retained vertex within 3 km of each original pin. Use the closest along-line cost to the relevant junction for interior vertices, prorating source metres by cumulative spherical length. Do not join interior vertices to other roads. Repeat at 1 km. Use the published decimal degrees as geographic coordinates, with no sub-metre claim. Increasing the radius must preserve or shorten each finite result. Restricting the links must never create a connection or shorten the minimum.

## Checks and scope

Verify the archive and internal metadata and review the dictionary before analysis. Check endpoint continuity, lengths, permissions and directions in representative records. Reproduce the same distances with an independent calculation or reversed graph. Compare the central case with the engine's exact integer boundary. Preserve the private inputs, graph diagnostics and per-pair values. Publish only code, nonidentifying aggregates and limitations. Keep this exercise separate from the winter benchmark, from the OSM layer and from issued plans. Any future use in the atlas needs evidence appropriate to that use.

Fuente: [INEGI, Red Nacional de Caminos 2026](https://www.inegi.org.mx/programas/rnc/#descargas). All transformations and interpretations are by the Baja Wind project. [Terms](https://www.inegi.org.mx/inegi/terminos.html).
