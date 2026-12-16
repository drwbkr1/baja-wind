# How much of the change depends on one starting station?

**December 16, 2026 UTC · Post hoc checks.** The [initial analysis](sensor_design.md) showed a positive pooled change, a northern loss, and several new calls from Cabo Pulmo. We saw the primary outcomes and the changed cases before choosing these checks. These comparisons probe that dependence. They cannot validate a new rule.

Keep all estimates fixed. At noon, for Thursday raw, recent readings here and the fitted scale, repeat the same counts and paired gain bounds in the following groups.

- Split by starting station, retaining all of its destinations. Also remove each origin in turn. Distinguish these results from removing that station from **both** ends of the trip.
- Leave out each Thursday in turn. Do not remove the corresponding week from any previous training. All fitting dates are in October.
- For calls that fell short of three hours, separate definite losses below zero, definite nonnegative gains below three, and cases where missing readings could change the sign. These are comparisons to staying, excluding any cost beyond setup.

These groups overlap. A station absent from a decision can still have provided October training data for the fitted scale. Do not call station removal a new geographic validation. Keep the original analysis and snapshot intact.
