# Do nearby beaches still look nearby by road?

**Exploratory plan · 30 December 2026 UTC.** The [parking replay](parking.md) found a free beach and a paid fallback with similar direct distances. The earlier OpenStreetMap tests for these drives gave very different lengths under permissive and stricter assumptions. The national layer currently covers opposite coasts. Freeze the following comparison before measuring its remaining pairs. The wind picks, the earlier crossing results and the identity of the example are known.

## Maps

Keep the [existing crossing layer](crossing.md) and its four scenarios. Apply the same algorithm from the frozen 2026 national road archive to every other ordered pair of distinct eligible overnight pins within 300 km direct. Use the same geographic bounds, surface restrictions and free endpoint allowances. Repeat with the separate larger-extent reverse search, checking all missing states and requiring numerical agreement within 1 mm for measured distances. Check that the two sets of keys are disjoint and cover every eligible ordered pair.

## Forecast comparisons

Reuse all 512 starts in the [parking design](parking_design.md). Select the original free beach wind pick before applying any parking screen. Show all-fee beach results separately. Keep the five local dates, either direction, no setup input, default comfort, direct radius of 100 km and all original weather and eligibility rules. Validate decisions in Python from the original receipts. Separate opposite-coast selections from other selections. Count distinct directed trips and distinct forecast issues alongside selections.

- First compare the national calculation with unpaved rural roads limited to the approaches and 1 km around each pin against the 100 km search radius. Count selections exceeding 100 km and distinct drives involved. Check the same selections against the Daytime cutoff. Count over both, over radius only, over cutoff only, within both and unavailable separately. Preserve the distinction between an unmatched endpoint and a disconnected graph.
- Repeat with broader road access, the 3 km endpoint allowance and both changes together. Round down to whole kilometres as in the atlas. Report how many comparisons change if rounded up. For a planner trial, never enter less than the minimum allowed distance. Re-evaluate the original choice at those distances, then add setup by noon local on day one. No substitution or reranking.
- Separately repeat these checks for the single free beach and the same-search paid replacement identified in the parking example, verifying that the live optional comparison selects that replacement. Keep those results out of the main counts. Do not infer differences in measured travel times or overnight permission.

The two fee filters, repeated drives, dates and weather are dependent. Report grouped counts only. Keep endpoint records, passable road assumptions and individual trip results separate from any actual driving evidence. No changes to scores, rankings, saved plans or search radii follow from map distances.
