# Would the drive fit the limit shared by two forecasts?

Exploratory design, December 31, 2026 UTC. A live preview showed a wind gain in two runs alongside a road warning. Exclude that issue. We have seen the [December agreement counts](agreement.md) and earlier [road comparisons](outing_road.md). Fix the joint comparison below before looking at its counts. This reuses development data.

Reproduce the [original selection](agreement_design.md), including the same receipt checks, forecast triplets, eligibility, 100 km direct search, dates, origins and destinations. Keep free camps and beaches at any fee separate. Report five days from tomorrow separately from waiting one day before the five days. Retain all current moves, then count the same drive passing the earlier forecast too at direct distance with setup by 9 AM. Use the shorter whole-kilometre wind limit and earlier setup deadline. Never reselect based on the maps or the next forecast.

Join the two existing [national road layers](rnc.md) in the direction of travel. For each agreement, compare the displayed one-way kilometres with that joint limit. Use the 1 km pin allowance first and repeat at 3 km as a sensitivity check. Classify in order.

1. No whole-kilometre entry fits, or either road distance is missing or unmeasured (less than 1 km). Keep incomplete comparisons separate.
2. The broader distance exceeds the limit even with unpaved rural roads allowed throughout.
3. A displayed distance equals the limit. Keep these boundary cases separate because distances round down. Count how many have a true map length over the whole-kilometre limit in metres.
4. Only the test limiting unpaved rural roads to the approaches exceeds the limit.
5. Both distances are below the limit.

Report counts, distinct directed pairs and distinct decision issues for each group. Also count how often the stricter distance exceeds the shared limit but stays within the current limit, how often both distances are below the limit with setup by 3 PM still supported, and how often the classification changes across radii. Verify the planner output against independent Python calculations with the original road measurements. Keep household details, station outcomes and winter evaluation outside the replay.

Overlapping dates, drives, options and weather make the counts dependent. These are tests of the same road map. Neither establishes vehicle access, a minimum distance, travel time or the value of moving. Keep the maps advisory. No changes to selection, alert rules or saved decisions.
