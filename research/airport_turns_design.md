# Can forecasts distinguish both directions of a wind difference?

Retrospective development diagnostic, fixed on 31 December 2026 before computing
these paired results. The sites, previous coverage audits and other autumn
results were already known. This is neither a preregistration nor an
independent replication. Keep the winter protocol and all atlas rules unchanged.

## Set up the comparison

Use all six previously screened IEM airports. Take every unordered pair within
200 km by great-circle distance in the frozen catalog, sorted by identifier.
Require distinct returned land points and a common local clock. Keep every
geographic candidate in the tables even if its history is one-sided. Retain
the previous zero-shift, 20-minute, 100 m screen flag for each end. These are
airport contrasts only. Do not relax the coastal screen for campsite work.

Use the seven archived 00 UTC Monday IFS runs. Fit on October 5, 12, 19 and
26, skip November 2, then evaluate November 9, 16 and 23. Use local Tuesday
through Saturday, 09 through 16 inclusive, 40 targets per run. MMML and MMTJ
use the north clock and the remaining airports use the south clock. Check
against the atlas clock. These are archived runs retrieved after the fact.

Choose the nearest printed airport minute within 20 minutes of each target.
Collapse identical records. Drop conflicting nearest records, ties or a
missing nearest speed without looking further. No interpolation, reusing a
report, retiming, or gust substitution. Pair the two selected records only
if their minutes are at most five minutes apart. Also score at zero and ten
minutes apart without changing fits, home, support flags or calls. Same
minute does not guarantee the same measurement window.

## Separate local experience from transfer

Work in mph. A large gap means A minus B is at least 2 or at most −2. A
two-sided training history needs at least 80 of 160 primary paired October
hours, with at least ten large gaps in each direction and each direction
represented in at least three weeks. Define the usual windier side by more
large hours in October, with no call on a tie. Define home by more paired
hours at or below 9 mph in October. On a tie omit the move comparison.

Before joining November observations, predict the signed hourly gap by
subtracting site speeds. Use a tie baseline, raw IFS, the October mean
report at each local hour, IFS plus mean October site error (report minus
IFS), and two transferred ridge corrections. Add the usual October sign as
a categorical baseline only. Fit speed methods on individual matched site
hours, once per station and target regardless of pairing. Require at least
five examples per station and local hour. Stop on insufficiency.

For each receiving region fit on October rows in the opposite region only.
Predict report minus IFS speed with speed, hours since initialization and
eight local hour indicators. Add east and north wind components in the
second fit. Use the exposure study's population standardization, unpenalized
intercept, mean squared loss plus 0.1 times squared coefficient norm, and a
zero floor on corrected speeds. No tuning or learning from November.

## Measure prediction and decision errors separately

Report matched hours, absolute gap error for numeric predictions, large
calls, hits and false calls by side, opposite large calls and the mean
of the two side recalls when both exist. Count days with both large signs.
Also count hits and support where the whole reporting interval preserves
a large gap. Apply the existing code sensitivity independently at both
ends (calm spans zero to one knot, positive integers ±0.5 knot with lower
limit one). This is a sensitivity assumption, not a measurement guarantee.
Show each pair, the three weeks separately at five minutes and the pooled
clock sensitivities. Avoid significance claims from dependent hours.

For each pair and run predict a switch only for at least five extra hours
at or below 9 mph over the 40 targets. The tie and habitual-sign baselines
stay. Freeze decisions on all forecasts. Sum destination minus home threshold
indicators on matched reports and allow each missing pair to add −1 to +1.
Classify a gain as supported at lower bound ≥5, below the hurdle at upper
bound <5, otherwise unresolved. Show calls and outcomes for every method.
This optimistic wind-only exercise ignores travel, access, setup, gusts and
stability. It cannot justify sending a camper anywhere.
