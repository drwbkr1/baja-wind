# What does a reported camping area tell us about a pin?

December 30, 2026 UTC. Exploratory check of private area references. We already inspected distances from the existing atlas pins, gaps in free beach coverage and the simplified display coastline. This plan precedes sampling the two original shorelines. No station outcomes, saved trips, GPS history or requests to a provider enter the check.

## Overlap and coverage

Treat a camp group as one area with a reported radius, regardless of how many positions it represents. The positions themselves are unavailable. Match every listed pin within that radius using spherical distance on a 6,371 km sphere. Include area pins, stops, holds and paid listings in the check. A match says only that a listed pin falls in the circle. Never apply its fees or access to the group. Report the number of areas with any match separately from the number of pins.

Use the existing eligible origins and a 100 km straight-line search for a different free beach forecast point as in the [Gulf comparison](gulf.md). Use the last complete archived run named in the private receipt. At origins without a comparison count areas that reach the search circle, first all and then only those without a listed pin inside. Keep the possible search intersection separate from the center distance. Do not assume a beach, a new wind point, a drivable route or that any lead is free.

## If we parked somewhere else in the circle

Compare full-resolution GSHHG and the fixed OpenStreetMap extracts from the [paired shoreline check](shore_pair.md). Record which side each puts the center on. Use the center plus 16 equally spaced bearings from north at half and full radius. Treat sampled points as a geometry test only. Use only points placed on land by both maps. Keep unavailable maps and fewer than two common land samples separate.

For each of 16 wind source directions, count water samples along three rays at 250 m steps through 10 km. Use the same angles and cutoffs as the [upwind comparison](upwind.md). Require a common pair of positions with at least 75% ocean at one position on both maps and at most 25% at the other on both maps. Report the number of areas with any such direction and the number of directions per area. Repeat at 1 km for sensitivity, using the first four steps. Also check the half-radius set alone, including the center when eligible. Treat all samples as dependent. No wind, shelter, safety or permission inference follows from the shape of a coastline.

Keep actual inputs, outputs and counts private. Publish the procedure, synthetic tests and an exercise with invented data. The atlas can show the location of a listed pin and the outcome of the shoreline check without producing a forecast for an area.
