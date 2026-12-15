# Can the terrain model distinguish two places in one forecast cell?

## Development check before looking at the two stations' winds

Use the Ensenada port and dam **catalog positions** as a test of the method. The [coastal check](coastal_minutes.md) already identified a shared land model point for one December issue. The autumn [transfer experiment](exposure.md) and its sensitivity to omitting Cabo Pulmo are known. A 2019 [CICESE thesis, PDF page 41](https://cicese.repositorioinstitucional.mx/jspui/bitstream/1007/2817/3/tesis_Jaramillo%20Torres%20Melissa%20Gabriela_15_ago_2019.pdf#page=41) reports a Vaisala WXT520 at the port coordinates for REDMAR. This historical reference cannot confirm the 2026 instrument or the accuracy of its coordinates.

Fix the following before extracting directional profiles for these points. Keep the check separate from validation and from the [winter design](protocol.md). No reading of either candidate's wind outcomes, no new forecasts or fitting, no decision rule change. Only use public station metadata, verified private geographic inputs and the already fitted models. Do not move a point to shore if the mask disagrees with the catalog.

## Cases

- Verify the original catalog and chart agreement for ENSB and the archived dam identity. Recheck that the archived land grid points coincide for the December 14, 2026 12 UTC issue. Keep that same hypothetical common input throughout. No inference that the points would share a cell on every date or after a shift.
- Use a hypothetical 00 UTC run at lead 20 hours, with the same speed and direction at both sites. Use 5, **10** and 15 mph, each at all 16 compass centers, interpreted as wind from the named direction. Weight directions equally. These cases have no assigned probabilities.
- Use the original 16-sector horizon and ocean features. Take the frozen October southern donor fits for northern targets, both with and without Cabo Pulmo. Compare raw IFS, direction only and direction with geography. Use the existing speed floor. Raw and direction-only must tie at both sites.
- Calculate the corrected port speed minus the corrected dam speed. Count a tie within 1e-9 mph. Show how often the two donor fits give the same nonzero sign. Report a separate absolute gap of at least 2 mph in both as an illustration of scale from the [pilot](feasibility.md). This is a one-hour contrast, distinct from the pilot's multi-day averages.
- Check that both sites' speed-scaled horizon and ocean features fall within their respective donor training ranges in both fits. Test each coordinate separately. Passing these limits cannot establish support for their combination or for the full predictor vector.

## Sensitivity

Move each coordinate 90 m north, east, south or west, keeping its original location as a fifth option. This is roughly one surface grid spacing and is a stress test, without assuming a known GPS error. Recompute the complete profile at each point, including its center height and directional means. Record how many of the five positions intersect land for each site. Keep all 25 combinations for the mathematical sensitivity analysis, including any positions over water. Never treat those as confirmed instrument sites.

At each speed count directions retaining the original nonzero sign across both fits, all placements and the two adjacent wind sectors as well as the center. Report the intermediate counts with placements alone and neighboring directions alone. Finally require the same sign **and** the feature range checks throughout. Count those also reaching the 2 mph gap throughout. Use all 16 directions as each denominator. Dependence across shifts, sectors and fits rules out independent-trial interpretations.

Even perfect stability could reflect a consistently wrong model. Preserve the candidates for a separate study with confirmed instruments, permissions and genuinely unseen weather. No results from this check can justify moving a camper.
