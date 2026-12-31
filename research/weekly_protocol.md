# Weekly campsite forecast study v1

**Prospective protocol · 31 December 2026 UTC · Stage 140**

Does disagreement with the preceding IFS forecast identify moves
that lose the last road estimate inside their wind limit? The primary
comparison is prior road disagreement versus persistence, with equal
cost for a missed loss and a false warning. This tests the stability
of a fixed decision under a forecast update. It cannot establish
wind accuracy, road access, the benefit of an actual move or traveler
satisfaction. No station data, personal trips, private browser pins or
[winter study](protocol.md) labels enter the experiment.

## Calendar and eligibility

Use eight consecutive Monday 00 UTC issues from **11 January through
1 March 2027** inclusive. Starting on January 11 keeps the travel dates
clear of the December development sample. Each week is one block.
Tuesday through Saturday and Wednesday through Sunday are alternative
five-day windows. They overlap within a block, never across blocks.
Weather, routes and forecast cells can still be related across weeks.
Use winter UTC offsets of 8 hours in BC and 7 in BCS through March 7.

* At **16 UTC Monday** simulate opening the atlas. Require a validated
  Monday 00 run with final receipt, verified local HTML build and sealed
  predictions strictly before opening. Use the Sunday 12 run only if
  embedded in that build, received before Monday's run and verified
  against its own original cache. Missing prior evidence stays missing.
* At **04 UTC Tuesday** check the same plan against Monday 12. Its
  receipt must follow opening. Require a separate confirmed page and
  sealed input before the check. Both local clocks are still on Monday.
  Never substitute later cycles, retrospective downloads or another
  camp. No recovery after a deadline. A build establishes availability
  at confirmation. It cannot establish a camper opened the file.
* Only a complete 216-hour original issue with all batches received
  from six hours after initialization onward can enter. Require a
  successful build with matching issue, data digest, request version and
  page digest. Record the first successfully sealed capture per slot.
  Repeated builds cannot revise it. Record incomplete writes separately
  from missing captures. A digest conflict stops scoring.
* The [December timing check](weekly.md) informed these hours. The
  shorter 12-hour deadlines lost six of 13 middle issues to late
  receipt. The study fixes 16-hour deadlines throughout. No outcome
  selected the hour. Do not score the prospective weeks until **2 March
  2027 at 04 UTC**. Keep the eight slots even if none qualify.

## Fixed experiment

Freeze the 62-site forecast roster, 32 eligible starting camps, cell
coordinates, four map tests including both approaches and the planner
used in [Stage 139](road_history.md) before the first Sunday issue.
Check frozen pin, state, coast, precision, fee, beach, camping eligibility
and weather request fields. Ignore new sites in the experiment. Changed
or absent enrolled fields or forecast cells exclude the affected issue.
Apply the fixed December road estimates to both forecasts. Report whether
the live map still supplied those estimates. Changed map layers do not
replace the frozen measurements. This isolates a weather change from an
update to the catalog or the mapping software.

Run 128 searches per available opening using both free camps and beaches
at any fee, both departure delays, 100 km direct radius, either direction,
default wind preferences and no user distance or setup entry. Compare
hours at 9 AM setup. Keep stays and empty searches. For proposed moves
require all four distances measured and at least one within the largest
permitted whole kilometre. Missing road coverage, no whole entry and
all four too long are distinct exclusions. Hold the selected pair,
dates and cells fixed. The preceding run need not rank the same camp
first. Count the same ordered pair, week and delay only once across
filters after checking identical predictions and results.

Commit the direct and road tests for the previous issue, the opening
result and the 1 mph example before later data become eligible. On the
same matched set compare four rules from the [prior analysis](road_history_design.md).

1. Persistence never warns.
2. Split warns if lowering speed and gusts here by 1 mph and raising
   both there by 1 mph removes the last fit. Floor each input at zero.
3. Prior direct warns when the previous run failed a direct test.
4. Prior road additionally warns when no whole entry or none of the
   four estimates fit its limit.

Apply the existing saved-plan wind review first and count reviews
separately. A loss requires a full next check without a review that
fails at direct distance or leaves no road fit. Never count unavailable
evidence as a quiet prediction, retention or loss.

## Reporting

Report every week's capture status, attempted searches, stays, empty
searches, proposals, exclusions, duplicate filter hits, reviews, matched
comparisons and distinct directed routes. Report each rule's hits,
misses, false warnings and correctly quiet decisions on identical rows.
The primary contrast is **prior road errors minus persistence errors
per comparison**, calculated within each contributing week and averaged
equally across those weeks. Also report pooled counts and all weekly
contrasts. Empty weeks stay in coverage and have no error rate. With
fewer than two contributing weeks label the contrast insufficient.
No significance claim, threshold search or operational policy change.
Keep all per-trip files local. A dry run on older archived weather is
development evidence only and cannot replace a weekly slot.
