# Why did reversing the mapped bearing reduce error?

Stage 129 · December 31, 2026 UTC · Exploratory follow-up to the
[simultaneous station comparisons](gain_evidence.md). Their pooled
scores and the [drive results](drive_update.md) are known. Record these
checks before computing new breakdowns or rotating the features.

## Fixed inputs

Use the October training sample, the original five retrospective Monday
issues and Tuesday updates, matched ten-minute reports, local hours,
upwind profiles and 9 mph threshold from those studies. Reproduce the
old predictions, decisions and minute counts. Rebuild the six station
profiles from the frozen surface and shoreline files. Check the wind
source bearing, clockwise sector rounding and motion vector separately.
No operational December 14 decisions, personal pins, winter outcomes,
reserved locations or new observations. No change to the atlas.

Retain the speed, time, direction, raw and hourly references. For the
October logistic transfer, turn the geographic lookup clockwise in
22.5° steps through all 16 sectors, jointly for hills and ocean. Apply
the same shift at fit and prediction. Leave the forecast vector, speed,
clock and dates unchanged. Use the original training rows from the
opposite region, regularization and normalization. Zero and eight steps
must reproduce the published upwind and reversed fits. Repeat those
two with hills alone and ocean alone. Keep the original check excluding
Cabo Pulmo as a donor. Retain every result. No tuning or selected angle.

## Where does the error differ?

After Tuesday noon setup, index the four unordered pairs consistently
and count each pair, week and hour once, regardless of whether anyone
would move. Check both directions agree on mirrored observations.
For Monday and Tuesday separately predict the second station's chance
of calm minus the first's. The observation is the same signed difference
in calm indicators at each matched mark. Decompose the mean squared
error using nested, matched-count weighted groups. Each part is a mean
square over the same matched marks.

1. Square of each pair's mean residual. A lasting difference across
   these weeks could be site history or prevailing weather.
2. Within each pair, variation of mean residuals across weekday and
   local hour combinations.
3. Within a given pair, weekday and hour, variation of the hourly mean
   residual between weeks. This tests tracking changes across weeks.
4. Variation between reports within the same hour. This is constant
   across models that give one forecast for the hour.

Use all available paired readings and account for empty hours. Check
the third component on slots with all six reports in every week. Also
report total error averaged equally over pair-weeks. For the primary
upwind versus reversed comparison, show results by pair and by week,
and recompute pooled errors leaving each pair or week out. Compare
with speed, direction and local hourly history. Fixed rates at the
same local hour cannot track changes across weeks.

## Does the result justify different drives?

Use the original five net hours rule on both starting sides. Preserve
the 40 hours at the origin and 37 at the destination. Count calls and
whether observed advantages cleared the threshold, fell short or
remained unknown. Bound mean equivalent hours versus staying and versus
the upwind model using shared missing reports with their signed weights
across all 40 starts. Score Monday plans and Tuesday replans separately.
Use all reports at each station for this decision check, even if the
other station is missing.

Four pairs share five weather weeks and three southern pairs share
stations. Repeated bearings, directions and forecasts are dependent.
Use no significance tests. A strong result for a turned profile cannot
establish a physical mechanism or performance at unseen camps.
