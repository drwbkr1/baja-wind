# If two atlas tabs show different forecasts

December 30, 2026 UTC. Exploratory application reliability study. In a two-tab reproduction with the December 29 runs, a simulated failure in one tab left three picks and a save button available in the other. The second tab also missed recovery. The [archive coverage](cache.md) and earlier [decision stability results](repeat.md) are known. This plan precedes the new matched preview counts.

## Which updates can put two usable previews side by side?

Use all 25 scheduled slots in the fixed [December file sample](repeat_design.md) and the 24 adjacent pairs. Require both original files, strictly increasing final receipt times and a newer file received strictly before the old file expires. Do not substitute historical copies. Simulate both tabs at exactly the time the new download finished. One still uses the prior file, the other uses the new file. Count absent and late pairs separately. Use actual receipt times as replay clocks only. No browser use or connection is inferred.

## Would it matter for a camper?

For each eligible pair and each of the 32 eligible starting camps, preview five full days starting tomorrow at the origin. Use the default preferences, free alternatives, 100 km straight-line radius in either direction, either coast, no setup or road input. Require the same local dates, candidate camps and grid points. Count watch, stay, move, newly suggested or withdrawn moves and changes of destination among moves. On each date at the original destination count daylight hours at 80 or better and sum over all five days. Report how often the two forecasts differ by at least five such hours in either direction, the same scale as the planner's one-hour-per-day gain test.

Separately simulate saving the older choice at the comparison time and immediately checking it against the newer run. Count major wind warnings using the existing saved plan rules. Verify the plan itself stays unchanged, including on a warning. This is a simulation of a late save. There are no personal records, weather observations or measurements of forecast accuracy in this comparison. Neighboring searches and successive runs overlap.

## Test the fix

Replay a missing wind response and a successful retry for every eligible pair using two clients sharing isolated storage. Check the warning, receipt times and all recovered series. Compare the second client's previews to the first. Independently reconstruct dates, winds and choices from the originals. Exercise real browser tabs offline, including a delayed notification, an open draft, a saved decision and an unrelated point list. Keep automatic network requests off.
