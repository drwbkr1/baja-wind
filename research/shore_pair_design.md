# How much does the choice of shoreline matter?

**December 30, 2026 UTC · Exploratory sensitivity analysis.** We know the [first experiment](upwind.md), including nine pins classified as ocean. The existing local road map uses a different coastline. In an initial screen of the nine, four projected more than 50 m inland on that map and five fell within its 50 m review band. Specify the rest of this analysis before deriving new ocean shares. The maps may share information. Neither has priority as ground truth.

## Paired geography

- Keep all 62 private pins and the 51 returned model points in the same frozen December 29 12 UTC snapshot. Include area pins and holds. Preserve the roster, approval state, original forecasts, scores and travel plans. Do not infer an entrance, a safe setback or a right to camp.
- Compare full resolution GSHHG 2.3.7 level one against the two December 7 OpenStreetMap France extracts used for local roads. Verify source receipts. Use original directed segments with land on the left, deduplicate overlap, close faces only against the window boundary and reject ambiguous, broken or contradictory polygons. Include islands and count shoreline contacts as land. Check signs using closest directed segments where the perpendicular falls within one segment. Check against local map fill where available. Preserve unknowns and document gaps.
- Report pin and returned point side disagreements. For the nine flags, retain the previous 50 m review band around the local map line. A coordinate is fixed in this test. A discrepancy may reflect geometry, scale, mapping date or shore definition. Actual parking could be somewhere else.
- Reuse exactly the [earlier sampling](upwind_design.md) at both coordinates. For each pin and sector, count a strong difference if one mapped ocean fraction is at least 75% and the other at most 25%. Compare both sources, direction included. Count agreements, disagreements and unpaired cases over all 16 sectors per pin, plus distinct pins and distinct returned points affected. Primary range 10 km, also report 1 and 5 km. Record the absolute difference in pin ocean share. Sector counts do not measure the frequency of actual winds.

## Station model sensitivity

Repeat the earlier six-station experiment with only the shoreline difference replaced. Use the original forecast bearings, same six returned points, opposite-region October training, fixed ridge penalty, five evaluation weeks and original references. Generate both sets of predictions before joining the evaluation readings. If any required station or forecast profile is unavailable, report the gap and withhold the paired model comparison. Reproduce the original results. Compare complete-hour Brier error, direction-only and speed-only references and changes in individual switch calls for the same 40 ordered noon starts. Also check north and south, omission of Cabo Pulmo as donor and 9 AM and 3 PM setups. Retain the previous missing-report bounds. No refit to evaluation cases, feature selection, winter data, Ensenada observations or camper reports. This reuses known development outcomes. No new validation or forecast correction follows.

## Use in the atlas

Show how the shorelines differ at a fixed pin and identify a strong upwind contrast that depends on the source. The existing forecast still drives the hourly display. Keep offline map checks independent of forecast availability. Fall back to the original displays when new evidence is missing, incompatible or incomplete. Keep precise positions, local geometry and case records private.
