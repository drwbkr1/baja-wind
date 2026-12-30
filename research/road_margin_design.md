# How much extra road distance changes a wind pick?

Exploratory extension of the [beach replay](gulf.md), after seeing the initial wind and setup outcomes. We have seen the two OpenStreetMap (OSM) screens for the two new drives and the four cutoffs in the atlas. We have not computed national road lengths for the new drives. This is a test of the decision rule under distance uncertainty. No individual drive has been verified in the field.

## Sample

Use the same 15 December 2026 12 UTC IFS issue, 100 km radius, default comfort settings and all-fees beach filter. Recover all 21 wind picks for moving from the four earlier northern Gulf starts with either direction. Keep the four changes from staying to moving after adding beaches as a separate subset. Repeat for northbound and southbound preferences. Preserve the leader, dates and direction penalty. Count distinct directed drives and calls separately. Keep the five-day opening visible. The two new starting camps had no moves and do not enter the sample. No new weather requests or use of winter observations.

## Distance and setup

Compare the direct distance with the original directed OSM screen and INEGI's national road network (RNC). Use the same three [RNC surface rules](rnc_design.md) with free endpoints within 1, 1.25 and 3 km of each area or site pin. The primary map comparison uses the local unpaved rule with 1 km endpoints. Keep a missing endpoint separate from a disconnected path or an unavailable OSM result. Compare missing and over-limit results against the 3 km allowance. Check national network results by reversing the calculation.

The direct reference uses the atlas's exact direct distance and minimum whole-kilometre entry. Use the already stored, floored OSM lengths. For RNC take the ceiling of source kilometres, with a secondary floor check. Never score a trip below the atlas minimum or treat missing lengths as zero. All screens can omit the final approach. No length represents a route, permission or current road conditions.

For each available length, calculate the difference between the largest whole kilometres meeting the Daytime rule and the proposed trip. Count over-limit trips, trips exactly at the limit and trips with room for up to 5, 10 and 25 extra km. The extra distances are hypothetical additions to the total one-way drive. They do not estimate the actual approach. Reapply the comfortable hours rule at noon and 3 PM local setup for the chosen drive. Report when a longer trip would remove a move even after it passed the setup check. Cross-check the cutoff, the first failing kilometre and trial outcomes with the actual planner. Publish grouped counts only. Do not infer accuracy or add automatic distance estimates to the atlas.
