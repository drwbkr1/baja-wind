# Can a 9 km wind forecast guide campsite selection in Baja?

**Exploratory study · 14 December 2026**

Use ECMWF IFS as regional guidance and test whether local adjustments improve decisions. The evidence supports building a station benchmark. It does not yet support ranking individual coves by shelter or promising skill on a 1 km grid.

## What the data support

| Question | Decision | Evidence and limitation |
|---|---|---|
| Can we match real reports to individual model runs? | Yes | 3,882 daytime speed matches at ten pilot sites, including 2,638 at six main sites. |
| Can we recommend moving on a small predicted advantage? | Withhold | Only 15 of 32 comparisons favored the right site for gaps below 2 mph within 200 km. |
| Can we learn a correction for a known station? | Test further | A simple offset helped all six stations on later dates. A time-of-day average was stronger overall. |
| Can we infer shelter at a new beach? | Unresolved | Too few verified pairs within the same cell. Sensor exposure, site representativeness and seasonal transfer need independent checks. |
| Does the [upwind shoreline difference](upwind.md) improve predictions at the six stations? | Keep as context | Brier error rose from 0.1849 to 0.2054 in the reused autumn weeks. Both models found two of twelve clear noon gains. |
| Does [changing the shoreline](shore_pair.md) fix that result? | No in this sample | Error was 0.2045 with OpenStreetMap. All 40 noon calls matched the first shoreline model. Eight atlas pins changed sides between maps. |
| Can we verify a change in camper comfort? | Unresolved | Weather stations measure wind. Comfort requires separate field labels and credible observations of alternatives. |

**December 15 follow-up.** The [sampling study](sampling.md) checked whether the station with more time at or below 9 mph led by at least three hours. Using six reports an hour kept the same location ahead on 14 complete comparisons, but two leads fell short and one newly qualified. Preserve the ten-minute reports. A future test of camping comfort will also need comparable gust intervals and observations that represent the camps.

The [La Paz comparison](shared_cell.md) examined two stations sharing a forecast point in all seven study runs. Reported speeds differed by 2 mph or more in 79 of 151 matched hours. Terrain and ocean exposure increased mean absolute gap error from 2.21 to 2.25 mph. Past readings at both sites helped, though which simple average led depended on retaining zeros. Instrument and reporting differences prevent attributing the gaps to shelter.

The [airport code audit](reporting.md) found that 34 differences of at least 2 mph persisted among 149 hours with neighboring station readings. These cases survived the tested rounding and ten-minute timing changes. Installation and averaging differences remain unresolved. Use a second pair with comparable instruments before attributing any local advantage to terrain.

The [Loreto comparison](loreto.md) shows why this matters. On the same 104 hours the La Paz hourly adjustment reduced mean absolute error in the airport gap by 0.83 mph against Loreto and increased it by 0.72 mph against Bahía. One station had limited coverage and the other had conflicting elevations. Keep the three sources together in future location splits. Neither comparison supports changing a camp's score.

**December 16 sensor study.** The [three-day replay](sensor.md) tested two days of recent readings at the starting station. The correction added five successful calls from Cabo Pulmo, but it also called for moving on every start there. At La Paz it prevented three losing moves. At San Felipe it missed a gain. Removing the November 26 issue put the average improvement between −0.11 and +0.10 equivalent hours per start. Missing reports and repeated locations limit the evidence. Record local observations separately before using any adjustment in a recommendation.

**December 16 follow-up.** In the [five-day station experiment](local_hours.md), adding upwind exposure to a model with forecast direction raised pooled hourly probability error in both extra weeks. It helped slightly in the south and hurt in the north. With noon setup, the best hourly model found none of four definite gains. A local speed offset found four, but needed history at both stations. More weather windows and comparable local observations are higher priorities than another round of features.

## Observations we could actually retrieve

The [SMN SIVEA portal](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php) returned 29 catalog entries from the two states, including a duplicate Los Cabos entry. We retrieved 28 distinct rolling station reports containing UTC timestamps and fields for wind speed, gusts and direction. [Coverage by station](summary/coverage.csv) counts available values at the selected times. Of 28 reports, 23 had at least 400 of 448 speed readings. Two of those showed zero in at least 446 hours. Mexican station coverage merits further investigation, particularly along the central peninsula.

Missingness matters. Mexicali EMA had no usable speed in the selected hours, one station had duplicate timestamps, and some files contained extreme spikes outside the chosen hours. SIVEA's local timestamps were unsuitable for assuming a uniform local clock. All joins used UTC.

Six airports supplied [6,142 routine reports](summary/airports.csv) in the same 56 days through [IEM](https://mesonet.agron.iastate.edu/request/download.phtml?network=MX__ASOS). Only 17 included a numeric gust. Missing gusts remain unknown. Airport reports are a secondary resource and were excluded from scoring. Near-coincident reports from multiple feeds require identity checks before counting them as independent sensors.

The [airport clock study](airport_screen.md) found no qualifying pair with the planned 15-minute tolerance around the hour. A follow-up matching routine reports to nearby ten-minute station readings found a possible Loreto–Santa Rosalía comparison. Coverage depends on how we handle halfway cases. Neither qualifying airport adds an unstudied geographic group.

[CICESE's La Paz network](https://ualp.cicese.mx/condiciones-ambientales-observadas-en-la-bahia-de-la-paz/) lists coastal sites including El Mogote and San Evaristo. Catalog dates vary. File access and usable overlapping wind histories there remain unverified. We have not established unrestricted redistribution rights for station data.

A [separate CICESE archive](coastal_minutes.md) supplies overlapping minute reports for channels ENSB and SNQL. The [location review](coastal_identity.md) found that the SNQL chart and catalogs place it in different research groups. Keep its actual location unresolved. Ensenada offers a possible test of a local contrast within one model cell. Confirm instrument independence, siting, units, averaging, timing and permitted use before scoring either channel.

The [Ensenada simulation](contrast.md) tested whether two existing terrain corrections could distinguish the port from the dam when given identical winds. At 10 mph none of the 16 directions retained a consistent ordering across all the tested shifts within the training ranges. The port coordinate also fell on water in the shoreline mask. These are limitations on applying the models. The actual ordering remains unmeasured.

## Experiment

1. Retrieve each Monday 00 UTC [IFS run](https://open-meteo.com/en/docs/single-runs-api) for October 5 through November 23, 2026. Use the 9 km model, land grid selection, and leads 0–167 hours. Record the returned grid coordinates. The [provider interpolates to hourly output](https://open-meteo.com/en/docs/ecmwf-api) after native spacing changes to three hours beyond lead 90 and six hours beyond lead 144. The day-seven curve therefore has limited timing detail.
2. Match October 5 through November 29 at 16–23 UTC, eight daytime samples per date. This common clock approximates waking hours and omits the late afternoon in some locations. Use the station report in the first minute of each hour and exclude duplicated hours. Compare the reported value with the model's 10 m speed. A station sample can differ from an hourly mean. Mask missing, negative or implausible speeds above 150 km/h, gusts above 200 km/h and directions outside 0–360°. These are screening choices, not complete instrument quality control.
3. The main convenience sample includes Cabo Pulmo, Todos Santos, La Paz, San Quintín, Playas Rosarito and San Felipe. Four other locations remain diagnostic. Loreto and Los Cabos have partial coverage. Bahía de Loreto lists an elevation of −25 m and Cabo San Lucas lists 322 m. Both need siting checks before serving as beach proxies. These selections were exploratory, made after inspecting coverage and metadata. [All ten results](summary/stations.csv) remain visible.
4. For days 1–3 and 4–6 of each run, average the 24 daytime forecasts per station before checking observations. Compare each pair using common observed hours with at least six per day. Score the sign of the speed difference. Day seven enters the hourly scores only. The 200 km straight-line filter illustrates geographic sensitivity. It includes four pairs separated by 77–119 km, with no routing or access inference.
5. The verification targets are later instrument reports from a separate source. Earlier observations at the same sites may have influenced initialization. Instrument lineage, averaging periods, siting and sensor height remain unverified. The cases share stations, weather events and initializations. Counts are descriptive and cannot be interpreted as independent trials or probabilities for a trip.

## How often did IFS pick the calmer station?

| Absolute difference in predicted three-day means | All six stations, all pairs | Pairs within 200 km | Within 200 km, all 24 observations |
|---|---:|---:|---:|
| Under 2 mph | 57/125 | 15/32 | 14/28 |
| 2 to under 4 mph | 30/60 | 6/14 | 6/13 |
| At least 4 mph | 29/36 | 7/11 | 6/10 |

[All 221 comparisons](summary/pairs.csv) include 57 within 200 km. Nineteen of 240 possible comparisons failed coverage. Among larger predicted gaps, 22 of 25 comparisons beyond 200 km were correct. This accounts for much of the stronger pooled result. The exploratory bins should not become alert thresholds.

[Hourly scores](summary/lead.csv) show 2.56 mph mean absolute error on day one and 3.06 mph on day seven. Over all days, speeds were 1.03 mph too low on average. Absolute error reached 5 mph in 448 of 2,638 matches. The model tended to underestimate at Todos Santos and overestimate at La Paz. This matters when comparing those two destinations.

### Two local checks

**Subsequent station review, December 15 UTC.** The Los Cabos station ID `CABOS` returned conflicting locations for overlapping observations. Its diagnostic row is preserved for reproduction only. Exclude it from geographic inference while the [location hold](operations.md#recovery-and-station-holds) applies. None of the six main stations or their pair comparisons uses this ID.

- **San Felipe** — An extra SMN–SEMAR pair 4.29 km apart mapped to separate grid points. Absolute forecast differences stayed below 1.2 mph in all 14 eligible windows. Only [3 of 14](summary/san_felipe.csv) orderings agreed with the reports. The forecast always favored the same station. Most differences were small and sensor comparability is unresolved. This example is separate from the six-station table.
- **Loreto** — Two listed locations 0.51 km apart received identical speed series. Their 113 matched hours had a median absolute difference of 7.87 mph. The elevation flag, missing periods and uncertain siting make this a data quality investigation. It cannot identify terrain effects.

## How much can a simple correction help?

Estimate an additive station offset and a separate station-by-hour mean on October 5–November 1. Apply both to November 2–29 at the same stations. Clamp corrected speeds at zero. [Per-station results](summary/baseline.csv) give approximate hour-weighted mean absolute errors of 2.83 mph for raw IFS, 2.50 mph after correction and 2.37 mph for the hour-of-day mean alone. The average by hour has no information about the upcoming weather. Its strong result makes it an important benchmark. This split checks later dates at known sites only. It does not validate interpolation to a new beach.

### Do nearby stations share forecast errors?

The [simultaneous error analysis](paired_errors.md) found that three-day wind errors at Cabo Pulmo and Todos Santos partly canceled in all six complete November comparisons. At San Quintín and San Felipe they added up in five of six. Preserving same-week errors helped describe the northern wind differences but hurt in the south compared with mixing weeks. An October station pattern alone chose correctly in 15 of 16 complete comparisons. These are familiar instruments over three later forecast weeks. Test whether their usual order ever changes before treating frequent correct choices as evidence of weather prediction skill.

### How much does the forecast date matter?

In the [six-week station comparison](week_match.md), raw IFS predicted the 9 mph threshold better on the correct dates for all four pairs. Correct dates also improved the travel results on two pairs. Between La Paz and Todos Santos, the speed screen favored the same direction each week and none of the six calls gained five equivalent hours. The upwind model missed all five definite northern gains. Local hourly history produced gains in the south without using the current forecast. Separate place preferences from the value of forecasting a specific week when evaluating future models. [Figure](summary/week_match.svg) · [Python exercise](learning.md#94-would-the-wrong-week-change-the-decision).

The [fixed outing comparison](outing.md) tested noon to 2 PM at both stations. Including terrain and water improved fixed-time choices over the direction model in the south, with no change in the north. The strongest noon result used only October event frequencies. It suggested the same three directed trips in each of five weeks. A future test should measure changes from that usual choice on new weather as well as the total gain. Neither a usual preference nor an effect at a station establishes a reason to move between camps.

Starting at the [October favorite](reversals.md) gave a stricter test of the value of changing places. Only one of 20 comparisons favored the alternative at noon. Raw IFS caught it but suggested ten losing moves and four ties. Terrain and water reduced losses compared with direction alone. The advantage shrank from nine outings to one when we summed scores before comparing stations. These familiar dates cannot establish whether a model recognizes genuine changes reliably. The only reversal came from the pair whose October order flipped in two of four checks leaving a week out.

The [five-day stay replay](stay.md) found six additional moves in 576 searches within 100 km when two strong days sufficed instead of three. Although all six initially offered at least five more hours after noon setup, only two had timely follow-ups. Those repeated a single route. The comparison supports explaining the tradeoff in the atlas. It leaves the effect of changing the rule on actual comfort unresolved.

The [8 AM check](daybreak.md) recovered a Daytime comparison for 10 of 29 original moves within 100 km. Five used the next forecast that arrived too late for a full overnight comparison. All ten still offered the required hours after noon setup. One missed the Daytime checks. The same weather example accounts for both conflicts in the wider search. At 100 km, 15 forecasts had expired and four mornings fell outside the archive. A field study should record when updates reach the traveler.

The [hourly comparison](gain_hours.md) followed 21 free-camp moves with an update by 9 AM at both camps. For noon setup, the two forecasts agreed on 308 of 379 hours originally favoring the move. Every drive still met the five-hour minimum, but every set of extra hours changed. Losing the longest stretch would have mattered more with 3 PM setup. Check persistence and observed wind separately. Overlapping forecasts can agree about the wrong hours.

In the separate [station comparison](gain_evidence.md), both forecasts favored moving in 181 hours after setup. At 481 of 1,070 matched ten-minute marks, only the destination was calm. Both sites were calm at another 288 marks. The advantage of agreement over the newer forecast alone shrank from 25.0 to 8.5 percentage points when comparing within eligible drives and weighting them equally. The upwind model had higher error than the speed model on the signed difference between stations.

The [16 map rotations](bearing_control.md) traced 69% of Tuesday’s reduction in error from reversing the lookup to San Quintín and San Felipe. There, the speed model beat both geographic alternatives. Across all four pairs, the reversal tracked changes between weeks better but gave up 0.138–0.154 equivalent hours per start compared with upwind. Check decision sensitivity near the travel threshold before considering any forecast correction. Preserve the winter study.

In the [combined setup and wind check](setup_wind.md), two beach searches on the same route passed either a three-hour delay or a 2 mph increase at the destination alone and failed with both. In the separate station experiment, declining sensitive moves could save or sacrifice calm time. Distinguish the latest setup that passes under a hypothetical change from the odds of that change. Keep these examples advisory.

In the [wind and distance replay](wind_distance.md), a hypothetical 25 km detour left 157 moves at noon. Changing wind and gusts by 1 mph at each end ruled out 124. A shorter distance alone could restore nine, spanning four ordered routes. A verified entrance distance could matter on these trips. The replay leaves actual routes, local wind errors and travel outcomes unresolved.

Only two of these nine cases fit [all four national road tests](road_gaps.md) after accounting for both approaches. They shared a route with an area pin. Three of 181 original proposals changed from over the limit to within it when the road search could omit 3 km instead of 1 km around each endpoint. None of the three changes survived counting the gaps. The straight-line allowance cannot establish the actual distance or prove access.

In the [surface sensitivity replay](road_sensitivity.md), 19 of the 181 opening proposals depended on allowing unpaved roads beyond the approaches. Lowering wind and gusts by 1 mph at the start and raising them by 1 mph at the destination eliminated 12 at direct distance. Every road estimate exceeded the new limit for four more. Three proposals across two routes retained a fit. This makes marginal moves useful cases for studying decision sensitivity. It gives no frequency of actual forecast errors or observed benefits from relocating.

The 139 proposals that fit all four map tests on the original forecast represent only 13 routes. [Station coverage at both ends](drive_stations.md) is the limiting factor for checking actual travel benefits. No route has separate station groups within 10 km of the two pins. Seven have a nearby station only at the destination. Before evaluating a local correction, check that station against a meter at the overnight spot and arrange simultaneous measurements back at the starting camp. A meter carried between sites cannot supply both outcomes.

[Later downloads](station_delay.md) did not restore any of the 24 missing daytime hours at the destination station shared by three routes. The collector logged a successful station download on each day from December 17 through 21. Assess completeness from report times and receipt times together. No conclusion about sensor failure or the skill of local wind predictions follows from this gap.

In the [receipt timing replay](report_lag.md) a six-hour delay advisory preceded the first existing speed flag by 20 hours and 19 minutes. All four delayed files belonged to that same episode. Two partial gaps followed files with timely report clocks. Keep the advisory separate from station selection and evaluate its usefulness on [fresh dates](report_lag.md#next-check-on-fresh-data) after the winter lock lifts.

For the [15 expired comparisons](reconnect.md) within 100 km, nine had an original forecast that arrived later the same day. Six depended on a run recovered a week later. Only two covered both camps by 9 AM and both used the same forecast points and run. The wider search included a late update with a major wind warning for the last date. The arrival time of an update and the time left to act on a warning are separate research questions.

## The next experiment

The [December 31 source check](fit_gaps.md) traced 15 missing La Paz hours to seven breaks between reports. One more 16 UTC gap since the [December 30 audit](fit_coverage.md) leaves the station needing 17 of the remaining 18 dates if the gaps persist. Two additional misses at that hour would leave at most two of four station pairs within 200 km for the full comparison. Regional transfer could still cover all four. Check whether longer station downloads fill the gaps before the fitting cutoff. The winter test remains sealed.

The first prospective step is the [winter station benchmark](protocol.md). Its schedule and baselines remain fixed. The [autumn replay](learning.md#2-does-a-better-wind-estimate-change-the-choice) and [directional exposure experiment](exposure.md) are exploratory. Upwind features proved sensitive to one training station and offered little evidence for anticipating changes in the usual station order. Expand independent geographic coverage before testing a more complex model.

The [coastal station screen](station_screen.md) found scope for a later northern test at Ensenada. Three pair comparisons there share one new location. A second candidate, Santa Rosalía, lacks a qualifying partner within 200 km. Finding two previously untested locations with simultaneous wind reports remains an open problem. Neither candidate has been scored or enrolled.

**Research question.** On unseen stretches of coast, do terrain and wind direction improve the choice of a calm three-day window beyond raw IFS, common local patterns and simple forecast correction?

1. Extend snapshots across winter and spring. Preserve model initialization, retrieval time, grid coordinates, source version, validity time and every issued decision. Preserve overlapping SIVEA reports before expiry. Check for revisions, duplicates, station moves, stuck sensors, changes of units, and unexpected timestamps. Confirm sensor heights and gust averaging windows before comparing gusts.
2. Expand the private catalog covering both coasts, sheltered coves and exposed headlands. Record beach orientation, openness by compass sector, access notes and driving distances. Vehicle orientation is outside the current scope.
3. Add terrain height above the site along upwind rays at several distances, slope, shoreline normal and over-water fetch. Encode forecast direction with east and north components. Fit a regularized residual model first, then compare a tree model with and without terrain. [La Paz wind research](https://doi.org/10.1007/s10546-014-9908-4) motivates testing hour and season, and [terrain downscaling research](https://doi.org/10.1002/2016JD025593) motivates testing exposure.
4. Keep neighboring sites, shared forecast cells and overlapping verification windows together. Reserve complete coastal sectors and later weeks. Separate train and test by at least the seven-day horizon. Fit transformations only on training data. For new sites, include a transferable regional hour-of-day baseline. Local offsets need prior site histories. Report by coast, lead, wind regime and site with uncertainty grouped by weather episodes. Keep this pilot in development data.
5. Collect simultaneous, comparably mounted readings at exposed and sheltered locations with documented sensor height and clearance from the van. Co-locate instruments before separating them, then swap positions to check sensor bias. With one moving van, log comfort at the visited site independently of the app. That alone cannot establish outcomes at the sites passed over.
6. Evaluate wind error, missed windy afternoons, pairwise ordering and comfortable daytime hours gained per extra driving hour. Against a stay-put policy, count unnecessary moves and changes to issued plans. Advance the model only if held-out improvements persist across sectors and do not increase serious misses. Define comfort and the minimum worthwhile gain before opening the test data.

### Testing the relocation planner

The [comparison of two forecasts with one drive](drive_maps.md) shows how a map warning can coexist with wind agreement. For departures tomorrow, both map distances were below the shared limit for all ten free-camp agreements and 14 of 15 beach agreements at any fee. A 3 PM setup still worked in ten and 13 cases respectively. These searches overlap. Measure one-way distances and actual time available outside before interpreting map fit as travel feasibility.

The [atlas failure time](operations.md#when-did-the-last-update-fail) records a local attempt. Browser requests, computer downloads and station collection can fail independently. A later success tells us when that client received a usable forecast. The interval between attempts mixes connectivity, user timing and provider availability. Keep it out of estimates of model publication delay and preserve the original receipt cutoffs in every replay.

The [saved wind shortcut](operations.md#saved-wind-at-your-current-camp) matches the camp’s displayed forecast to the current UTC hour during an outage. It can show what the last run predicted even after the 24-hour pause. Keep these views outside the [prospective benchmark](protocol.md). The time a prediction was viewed cannot substitute for its original receipt, and the check-in log continues to exclude failed and stale forecasts from matched observations.

In a [five-day replay](outing_road.md), 931 of 1,980 ordered comparisons offered at least one extra comfortable hour with a 9 AM setup. Only 516 still offered it at 5 PM. Both 1 km map tests exceeded an illustrative 100 km road budget for 201 of those 516 comparisons. Repeated forecasts and drives are dependent. Collect actual setup and travel times before interpreting any mapped distance as a likely arrival hour.

The [five-day pin comparison](operations.md#comparing-five-days-from-a-private-pin) uses two forecasts available at the time of comparison. Its range varies the setup hour only. Replaying a listed forecast as a simulated pin checks the calculation across real wind patterns. It cannot establish which site would have felt calmer. Testing that claim would require independent observations at both spots over the same dates. The comparison does not enroll private pins in the station study.

The [optional meter entry](operations.md#recording-a-meter-reading) preserves original units, the reported averaging period and a separate observation time. A first field comparison should keep a consistent instrument, height, exposure and measurement schedule across calm and windy periods. Check the instrument clock and preserve its original data. Distinguish the meter's sampling interval from the forecast target hour and [gust definition](gust_timing.md). The log reports timing coverage. We have no field validation of these entries, no automated sensor feed and no basis for a correction at another beach.

[Private pin check-ins](operations.md#checking-in-at-a-private-pin) can pair a self-reported impression with a forecast that was available before the hour. The location key separates positions even inside one forecast point. Keep unmatched impressions, log both calm and windy periods and record shelter before inspecting scores. These voluntary reports describe the visited spot only. They cannot tell us how the alternative camp felt or replace measured wind in the station benchmark.

The [station-day study](day_flag.md) checked sustained speed at six stations. The raw forecast caught 13 of 30 dates with at least one reading above 9 mph in every daytime hour. Adding upwind terrain and sea exposure to speed and direction increased Brier error from 0.1138 to 0.1664. A station-specific speed adjustment reduced classification errors by four, three of them at Cabo Pulmo. Test local measurements on later visits before generalizing that result to a camp.

In the [five-day replay](low_days.md), 57 of 186 leading free beach picks displaying 80 or higher included a day when every daytime hour scored below 80. Across free beach picks of **all** scores, 125 of 139 distinct flagged dates with timely updates kept the flag. Only eight forecast points contributed. Forecast agreement cannot establish whether the day actually felt windy. A field check should retain the original forecast and compare all eight daytime hours against observations at the parked van, including dates that carried no flag.

The [shared forecast check](peer.md) found three eligible camp pairs with identical forecasts. Across their 120 daytime pair-hours the first kilometer and the full 10 km of upwind water flagged different hours. Five of six positions were approximate. Before using a shoreline contrast to choose between these camps, measure wind simultaneously at both actual parking spots and check whether the ordering changes with direction.

In the [wind direction replay](direction.md), 139 of 596 station hours with both winds at least 5 mph fell outside the predicted compass sector and its two neighbors. Switching from forecast to reported bearing changed the mapped ocean fraction by at least 25 percentage points in 104 hours. A station adjustment improved mean angle error by 0.45° while raising that count to 108. Evaluate directional features against the eventual decision as well as angular error. Direction units remain implicit at four stations.

The [local La Paz regressions](pair_wind.md) used observations at both ends. Adding terrain and ocean exposure to wind and time increased mean absolute error from 1.962 to 1.972 mph. Averaging geography over three sectors found 19 of 34 persistent gaps but missed both persistent gaps with stronger SMN reports. Future comparisons should report hits in both directions and require a new period with enough reversals. A single pair cannot establish performance at unmeasured beaches.

The [airport comparison](airport_turns.md) found 86 large differences opposite the usual October order across four pairs. A local correction reduced mean absolute error by 0.48 mph but caught only 32 of those 86, down from 40 with raw IFS. None of the pairs qualified for coastal inference at both ends. Even with the extra variation, nine of twelve five-day comparisons lacked enough paired observations to resolve a five-hour advantage. Check synchronized coverage before using these reports for a relocation test.

The [clock audit](meter_clock.md) found incompatible report times in 169 of the 181 missing comparisons. None had an alternative pair within the original windows. Counting the known side of the other twelve narrowed one unresolved trip below the threshold in a sensitivity check. For future work, record the actual observation interval and compare timestamps directly. Two reports can each fall within five minutes of a planned time yet be ten minutes apart.

The [December timing comparison](meter_networks.md) found unique matches within five minutes in 2,069 of 2,160 hours when using :40 at SMN and :45 at SEMAR and airports. Only 1,478 were exact printed minutes. The airport result was sensitive to the objective. More reports matched within five minutes at :45, but more matched exactly at :40. Preserve the actual measurement time and record why the observation was taken. Timing alone provides no evidence of shelter or forecast accuracy.

The [report timing experiment](report_choice.md) illustrates why we now ask what prompted a private check-in. Across 703 airport hours, raw IFS mean absolute error ranged from 3.28 to 4.35 mph depending on which conditions received more weight. At four airport pairs, favoring windy conditions at home changed a mean loss of 1.82 calm hours per 40 into an apparent gain of 6.95. None of the twelve full windows guaranteed five extra hours after accounting for missing pairs. Keep self-selected reports separate from planned measurements and retain a record of missed opportunities before attempting any adjustment for selection.

Screen size can change which camps a traveler considers. In the [map area check](map_area.md), the first local pick differed between phone and desktop at six of 32 map centers with all fees at 8× zoom. Keep the set of eligible camps fixed when comparing forecast methods. The planner continues to use its own distance and fee settings independently of the map rectangle.

The [atlas planner](operations.md#stable-relocation-plans) now compares staying with nearby alternatives across several dates. It prioritizes daytime comfort and charges a score penalty for distance and backtracking. Saved plans retain the original forecast and settings. A large decline at the selected camp prompts a review. Changes in competing camps' rankings leave the decision alone.

Export private decisions before the browser's 30-entry limit. Separate comparisons without an eligible alternative from decisions to stay. Record actual travel, driving time and independent comfort observations separately. The pilot evaluated wind speed over a fixed UTC window. It cannot validate the [comfort scores](operations.md#wind-comfort), the relocation thresholds or the benefit of moving. Travel costs currently use straight-line distance. Road routing, terrain corrections and independent weather alerts remain future work.
