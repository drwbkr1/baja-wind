# Baja Wind

Can a seven-day wind forecast help a van camper choose between a few days here and a few days farther down the Baja California peninsula?

The offline atlas compares Daytime and General comfort, accounts for driving and setup, and keeps a saved decision stable through small changes. The public repository includes the application code and research results. The campsite list, generated atlas, forecast archive and travel decisions stay private.

[Plan a stay](research/operations.md#stable-relocation-plans) · [Check a forecast](research/operations.md#checking-a-saved-forecast) · [Explore the evidence](research/feasibility.md) · [Learn with Python](research/learning.md)

**Stage 177 · [What did the forecast say at 9 AM?](research/daytime_replay.md)** A drive can look better at noon simply because you have already used the calm morning at your current camp. Tap the saved drive to see the earlier Daytime comparison alongside the hours left. The atlas shows it only if the current forecast arrived in time. [Check the timing in Python](research/learning.md#177-which-forecast-was-available-at-9-am).

**Stage 176 · [Is there still time for the saved drive?](research/home_hours.md)** On travel day, the home screen shows when you need to be set up or why the remaining hours fall short. Tap the estimate to check the drive. In a replay, one move fell below the minimum between noon and 12:01 with the forecast unchanged. [Explore the cutoff in Python](research/learning.md#176-what-can-change-in-one-minute).

**Stage 175 · [Can I still start a full wind average?](research/meter_start.md)** If you missed the start, the offline guide shows the next full interval alongside the target for a running meter. In a five-day replay, waiting an hour lost three possible station comparisons and gained five. [Recreate the paired counts in Python](research/learning.md#175-what-does-a-net-gain-hide).

**Stage 174 · [Would a meter reading line up with a station report?](research/meter_camps.md)** The offline guide can show the other station’s suggested minute. In five December days, picking that minute made 30 more camp comparisons possible. They reused station reports already matched elsewhere. [Count the distinct observations in Python](research/learning.md#174-do-more-matches-mean-more-observations).

**Stage 173 · [How close is a useful wind report?](research/camp_stations.md)** The station card shows report age and location warnings before you open it. Searching beyond the nearest station found a coastal report at most six hours old within 50 km on 64 additional checks out of 868. All 64 had an option in the same geographic group. [Count camps and repeated checks in Python](research/learning.md#173-how-many-camps-gained-a-wind-reference).

**Stage 172 · [Which Santa Rosalía station are we looking at?](research/rosalia.md)** Two descriptions of the same station number put it about 32 km apart. The atlas skips the disputed maritime entry and explains the change under **Nearest mapped station**. Collection continues. [Check the terrain evidence in Python](research/learning.md#172-could-the-nearest-terrain-point-be-misleading).

**Stage 171 · [Can nearby stations tell us which beach will be calmer?](research/short_pairs.md)** In a camp’s **Wind** tab, open **Nearest station** to see why a report may describe different conditions. The study found nine nearby pairs with recurring overlap in the recent layer. Only the two La Paz stations passed both the timing and coastal checks, and they use the same forecast point. [Recreate the counts in Python](research/learning.md#171-where-did-the-nearby-pairs-go).

**Stage 170 · [Can a nearby station stand in?](research/outing_transfer.md)** In two December weeks, pooling two regional stations estimated outing risk better than using the nearest alone. Even the closest pair was 76.6 km apart. In **Menu → Wind research → Outing times**, open **Can a nearby station stand in?** to explore individual stations. [Compare false alarms in Python](research/learning.md#170-which-mistakes-are-we-willing-to-make).

**Stage 169 · [Is waiting worth it?](research/shared_margin.md)** In **Menu → Wind research → Outing times**, try switching **Ready by** from 9 AM to noon. Waiting for the calmest three hours helped at noon and cost outings in the morning in the two main weeks. [Open the offline comparison](research/margin_view.html) from a local checkout or [compare choices in Python](research/learning.md#169-why-can-the-net-change-be-a-range).

**Stage 168 · [How often did two forecasts miss the same wind?](research/shared_start.md)** In the main station comparison, 13 of 44 three-hour outings that both forecasts offered exceeded the sustained wind limit. Five more had gaps. In the atlas, **Both** means two runs of the same model share a start. [Count the outcomes in Python](research/learning.md#168-what-does-agreement-buy-us)

**Stage 167 · [Does the same outing still fit?](research/outing_update.md)** When you check a saved drive against new wind, expand **Time outside · Latest** and **Days with time outside**. Compare start times for two, three or four hours at the destination. A later start may save the outing. [Try the comparison in Python](research/learning.md#167-can-we-keep-the-same-start)

**Stage 166 · [Will there be time for an outing?](research/outing_days.md)** Open **Days with time outside** in a stay explanation or a trip’s comfortable hours. Compare how many dates offer two, three or four hours in a row at either camp after setup. [Try finding a stretch in Python](research/learning.md#166-can-we-fit-in-a-three-hour-outing)

**Stage 165 · [More comfortable hours, still a stay?](research/hour_counts.md)** Open **Why?** next to a stay recommendation. When the other camp adds hours but misses the Daytime target, compare both camps before travel. See when a small change to what counts as comfortable would cost you the hours you need. [Try it in Python](research/learning.md#165-can-you-gain-hours-and-lose-points)

**Stage 164 · [When should I try again?](research/operations.md#when-to-try-again)** If a wind update comes back with gaps, the atlas suggests a time to check again in your current camp’s time zone. You can retry sooner. Your saved plan stays in place and new comparisons wait for complete wind. [Try the clock in Python](research/learning.md#164-when-can-i-check-again)

**Stage 163 · [When would moving put you ahead?](research/travel_day.md)** Open **Why stay?** to see the first day and the whole stay for each setup time. A trip preview now shows the travel-day difference beside the forecast gain. **Check before leaving** keeps your original time separate from a trial. [Try it in Python](research/learning.md#163-when-does-a-move-stay-ahead)

**Stage 162 · [Can another station stand in?](research/borrow_wind.md)** In **Wind research → Station trips → Arrival day**, try borrowing a wind correction for a place without observations. On five autumn weeks it helped some moves while increasing destination wind error. Live forecasts and trip rules are unchanged. [Python exercise](research/learning.md#162-can-a-shared-wind-correction-change-a-decision)

**Stage 161 · [Did the afternoon repay the drive?](research/first_afternoon.md)** Open **Station trips → Arrival day** under **Wind research**. See the morning lost to travel, the first afternoon and the rest of a five-day stay. Explore how requiring one extra hour that afternoon would change the historical trips. [Try it in Python](research/learning.md#161-did-the-afternoon-cover-the-morning)

**Stage 160 · [How much would setup time change a stay?](research/stay_time.md)** Tap **Why?** beside a stay recommendation or expand **Why stay?** in a new trip preview. See every check the leading alternative missed and the forecast hours gained or lost at four setup times. [Python exercise](research/learning.md#160-was-setup-time-the-deciding-factor)

**Stage 159 · [Should most days be better?](research/better_days.md)** In **Menu → Wind research → Station trips → Better days**, test the effect of requiring three better days out of four. In five historical weeks, this check alone stopped two worthwhile moves and one losing move by the station measure. Omitting one station pair reversed the result. [Python exercise](research/learning.md#159-which-moves-did-the-rule-actually-stop)

**Stage 158 · [Would you still drive for three days?](research/short_stay.md)** Open **Leaving early?** in a move preview to check shorter stays at the same destination. Six of 38 five-day trips passed at three days and fell short at four. [Python exercise](research/learning.md#158-which-trips-changed-at-four-days)

**Stage 157 · [How much does 80 matter to a drive?](research/score_margin.md)** Expand the forecast hours in **Stay or move?** to see what happens if both camps count hours at 75, 80 or 85. The planner still uses 80. [Python exercise](research/learning.md#157-which-check-caught-more-shortfalls)

**Stage 156 · [Did the drive gain as much as forecast?](research/gain_size.md)** In **Menu → Wind research → Station trips**, compare predicted and measured gains at station pairs. Try a higher minimum or add a cost for moving. [Python exercise](research/learning.md#156-how-much-does-a-move-cost)

**Stage 155 · [Did the next forecast keep the five-hour gain?](research/drive_retention.md)** Open **Menu → Wind research → Move forecasts** to compare the planner with simply choosing the largest gains. Inspect missing updates, repeated trips and the full wind decision. [Python exercise](research/learning.md#155-how-much-can-missing-updates-change-the-answer)

**Stage 154 · [Check a drive from the map](research/operations.md#comparing-an-outing-with-staying)** Tap a camp to see why it does or doesn't justify moving. Carry its setup time into the planner for a road check. [Higher wind picks](research/map_drive.md) · [Python exercise](research/learning.md#154-which-higher-picks-would-you-drive-to)

**Stage 153 · [How late can you set up?](research/operations.md#what-is-left-after-the-drive)** The move preview now shows the comfortable hours you gain if you meet the setup deadline. Expand it to see what arriving late costs. [December replay](research/setup_range.md) · [Try it in Python](research/learning.md#153-how-late-can-you-set-up)

**Stage 152 · [Restore wind check-ins](research/operations.md#restore-wind-check-ins)** Moving the atlas to another device? Preview one or more private exports offline, then restore just the missing entries. The atlas skips conflicts and preserves original forecasts. [Eight-version replay](research/log_transfer.md) · [Try it in Python](research/learning.md#152-which-check-ins-should-be-restored).

**Stage 151 · [Keep a wind check-in after a storage failure](research/operations.md#recover-an-unsaved-check-in)** Retry the original save or export the tab copy before closing. You can now record a sheltered seat and an exposed wind meter separately. [Why the original hour matters](research/log_recovery.md) · [Try the comparison in Python](research/learning.md#151-what-changes-when-you-save-again).

**Stage 150 · [Can a wind correction travel across Baja?](research/daily_transfer.md)** A model trained in the other region cut hourly error from 2.89 to 2.54 mph and left every daily station choice unchanged. Adding direction, terrain and ocean picked the calmer station 56 times out of 96, compared with 58 for the original forecast. Try **Menu → Wind research** in the atlas or [compare the models in Python](research/learning.md#150-why-did-every-choice-stay-the-same).

**Stage 149 · [When two forecasts agree](research/daily_order.md)** Across 25 dates and four station pairs, both runs picked the same station in 79 comparisons with enough reports. The chosen station was calmer 51 times. The [drive preview](research/operations.md#did-the-previous-forecast-agree) explains the shared distance limit and why the model can still miss local wind. [Compare the choices in Python](research/learning.md#149-when-is-the-newer-forecast-right).

**Stage 148 · [Which camp changed?](research/operations.md#why-a-saved-move-falls-short)** When a saved drive falls short, open **Daily gains** to compare both camps before and after the update. [Five of 14 five-day moves](research/drive_changes.md) kept enough comfortable hours but missed another wind requirement. [Try the warning comparison in Python](research/learning.md#148-would-an-earlier-warning-have-helped).

**Stage 147 · [Which extra hours do both forecasts show?](research/operations.md#did-the-previous-forecast-agree)** A drive preview now lists when both forecasts expect comfortable time only at the destination. Changing setup time updates the list and net gain. On [one recurring two-day route](research/shared_hours.md), six of eight comparisons gained enough time in consecutive forecasts at noon setup. Three did at 3 PM. [Try it in Python](research/learning.md#147-do-the-same-hours-still-favor-moving).

**Stage 146 · [Check access at either end](research/operations.md#check-access-at-either-end)** Switch between Start and Destination on the local map to compare parking notes, overnight reports, fees and sources. The map uses current atlas notes while a saved comparison keeps the original evidence. [Why two entrances matter](research/entrance_pairs.md) · [Try the comparison in Python](research/learning.md#146-which-two-entrances-would-you-check).

**Stage 145 · [Which entrance needs checking?](research/operations.md#which-entrance-needs-checking)** The atlas now identifies a missing road match at the start, destination or both. Open the relevant local map and return to the drive without losing your entries. Four approximate pins accounted for [all 21 incomplete two-day comparisons](research/road_ends.md). [Count the affected entrances in Python](research/learning.md#145-how-many-entrances-need-checking).

**Stage 144 · [Is the drive too long?](research/operations.md#check-the-road-distance)** The home screen flags drives where even the shortest map estimate exceeds the one-way limit justified by the wind gain. Each alternative has its own check. In the [December replay](research/card_roads.md), three of 33 five-day move previews exceeded the limit on all four estimates. All three involved the same route. [Check the alternatives in Python](research/learning.md#144-would-another-drive-fit).

**Stage 143 · [Which wind pick is worth the drive?](research/operations.md#why-can-the-first-wind-pick-differ-from-the-suggested-drive)** Choose your current camp to see why each wind pick fits or falls short. In a [five-day replay](research/pick_fit.md), the exact drive appeared among the three cards in 25 of 33 move previews. **Near my camp** at 100 km brought the other eight into view. [Compare the searches in Python](research/learning.md#143-where-did-the-drive-appear).

**Stage 142 · [Did the stations report at the same time?](research/station_pairs.md)** [Report times](research/operations.md#station-distances-for-a-move) shows the gap between the latest readings on a proposed move. Within 25 km of both camps, searching earlier reports found 14 matches across just two routes. None had both readings within the last hour. [Explore report age in Python](research/learning.md#142-how-old-is-the-best-pair).

**Stage 141 · [How recent is the wind report?](research/operations.md#station-distances-for-a-move)** The trip comparison shows the age of each station report and marks it archived at 24 hours, even offline. In a [December replay](research/station_age.md), six hours offline left at least half the pins with archived reports on six of twelve dates. [Compare stations and pins in Python](research/learning.md#141-when-does-a-report-become-archived).

**Stage 140 · [Weekly campsite study](research/weekly.md)** Eight Mondays from January 11 to March 1, 2027 will test whether the previous forecast helps identify a drive that loses its advantage. The atlas builder records private predictions before the update becomes available. The [protocol](research/weekly_protocol.md) fixes both deadlines and keeps each week's travel dates separate. [Try the December rehearsal in Python](research/learning.md#140-which-forecasts-arrived-on-time).

**Stage 139 · [Which days changed the decision?](research/operations.md#why-a-saved-move-falls-short)** When a saved move falls short, **Daily gains** compares each date and shows every reason. In 56 [three-forecast comparisons](research/road_history.md), using earlier disagreement as a warning caught nine losses and raised 14 false alarms. The earlier forecast stays optional. [Explore the trade-off in Python](research/learning.md#139-what-does-the-road-check-add).

**Stage 138 · [Did the next forecast still justify the drive?](research/road_followup.md)** In five of 99 follow-ups, the wind still favored a move at direct distance but every map estimate exceeded the new limit. [Check before leaving](research/operations.md#check-the-updated-road-limit) now compares the two limits on the same roads. [Count false alarms in Python](research/learning.md#138-how-many-false-alarms).

**Stage 137 · [When do unpaved roads change the answer?](research/road_sensitivity.md)** The planner now explains why map estimates disagree. In 19 mixed cases, the surface rule made the difference. With 1 mph less wind here and 1 mph more there, only three still had a road estimate within the limit. [Compare roads](research/operations.md#check-the-drive-before-saving) · [Try the replay in Python](research/learning.md#137-when-does-the-road-change-the-answer).

**Stage 136 · [Is the drive worth the wind gain?](research/operations.md#check-the-drive-before-saving)** When all four map estimates exceed the wind limit, Save plan shows the shortest estimate and lets you enter your own distance. This applied to 14 of 181 archived proposals across seven routes. [Count the warnings in Python](research/learning.md#136-how-many-moves-would-show-a-warning).

**Stage 135 · [How old was the report when it arrived?](research/report_lag.md)** The [archive check](research/operations.md#report-age-at-download) now points out delayed station files. In one December gap this would have given about 20 hours of additional notice. [Compare the timing in Python](research/learning.md#135-how-early-was-the-warning).

**Stage 134 · [Can one station tell us which camp was calmer?](research/operations.md#station-distances-for-a-move)** The wind comparison now flags a shared station and shows the distance from each pin to its station and forecast point. [A three-day reporting gap](research/station_delay.md) persisted through later downloads. [Check the receipts in Python](research/learning.md#134-did-the-missing-hours-come-back).

**Stage 133 · [Could we tell whether moving helped?](research/drive_stations.md)** On 13 routes that fit all four road tests, only one had a weather station within 10 km of both camps. Both camps used the same station. [Explore how the search radius changes coverage](research/learning.md#133-can-one-station-count-twice).

**Stage 132 · [Do the last kilometres matter?](research/road_gaps.md)** The [road table](research/operations.md#compare-road-surfaces) now counts the gaps from both camp pins to the road. Of nine moves that could work on a shorter drive under a wind change, seven exceeded every map test. The other two were on one route with an uncertain entrance. [Explore the counts in Python](research/learning.md#132-do-the-last-kilometres-matter).

**Stage 131 · [Would a shorter drive help?](research/wind_distance.md)** The [wind examples](research/operations.md#what-if-the-wind-is-off-by-2-mph) show when the gain is too small at any distance and when a shorter one-way drive could work. In one replay, shortening the drive alone could rescue 9 of 124 moves that fell short. [Try another detour in Python](research/learning.md#131-would-a-shorter-drive-help).

**Stage 130 · [Would later setup change the drive?](research/setup_wind.md)** Open [What if the wind forecast is off?](research/operations.md#what-if-the-wind-is-off-by-2-mph) to see how early you need to be ready at the destination under each wind example. A late arrival and a small change in wind can matter together. The trial leaves saved plans alone. [Explore the tradeoff in Python](research/learning.md#130-should-we-skip-the-drive).

**Stage 129 · [Why did looking downwind score better?](research/bearing_control.md)** One station pair accounted for 69% of Tuesday’s error reduction. The reversed model changed three travel decisions and lost calm time compared with the upwind model. The planner stays unchanged. [Separate the effects in Python](research/learning.md#129-where-did-the-error-fall).

**Stage 128 · [Would staying be calm too?](research/gain_evidence.md)** Tap any hour under [Check before leaving → Time outside → Gains](research/operations.md#which-extra-hours-survived) for both scores, winds and gusts. When two station forecasts favored moving, the destination was calm in 72% of matched readings. Only 45% showed calm wind there and wind above the threshold at the starting point. [Compare the readings in Python](research/learning.md#128-is-calm-the-same-as-a-gain).

**Stage 127 · [Which extra hours survived?](research/gain_hours.md)** On a saved move, open [Check before leaving → Time outside → Gains](research/operations.md#which-extra-hours-survived). See which hours still favor the drive and whether missing one stretch would erase the margin. The original plan stays put. [Try the comparison in Python](research/learning.md#127-did-the-same-hours-survive).

**Stage 126 · [Why check in now?](research/report_choice.md)** The [private wind log](research/operations.md#wind-check-ins) can now separate readings planned in advance from ones prompted by the weather. In an airport replay, favoring windy moments at home reversed the apparent benefit of moving. The planner is unchanged. [Try a five-day sample in Python](research/learning.md#126-how-often-does-a-short-log-disagree).

**Stage 125 · [Which minute fits the station near camp?](research/meter_networks.md)** The [meter guide](research/operations.md#plan-a-meter-reading) now suggests :40 for SMN and :45 for SEMAR and airports. Choose either time manually. In December, :45 landed halfway between two SMN reports in 683 of 720 hours. [Python exercise](research/learning.md#125-how-many-matches-would-change).

**Stage 124 · [When should I read a wind meter?](research/operations.md#plan-a-meter-reading)** Open **Wind check-in → Plan a meter reading** for a suggested time at camp and in UTC. The form flags averages that cross the hour. In a [timing study](research/meter_clock.md), 655 of 720 airport hours had a report within five printed minutes of :45. A minute later that fell to 429. [Python exercise](research/learning.md#124-what-does-one-minute-cost).

**Stage 123 · [Which hours would I give up?](research/operations.md#which-hours-change)** Open the comfortable hours line and choose **Totals** to see which hours favor staying or moving. In a separate [airport study](research/airport_turns.md), a simple correction improved average error but missed more cases when the usual windier side changed. [Python exercise](research/learning.md#123-would-moving-gain-five-hours).

**Stage 122 · [Which site will be windier?](research/pair_wind.md)** Two camps can share one forecast and have different shorelines. Inspect the water upwind of each pin by hour and open that time on the wind chart. In La Paz, none of the models caught the 19 hours when the SMN station reported winds at least 2 mph stronger than the airport. [Python exercise](research/learning.md#122-which-station-did-the-model-miss).

**Stage 121 · [Can an open file delay a departure check?](research/build_waits.md)** The atlas verifies identical files in place and retries brief Windows access errors. In a December replay, five extra seconds preserved every morning comparison. With 30 seconds added, a single update missed four free-camp checks. [Recovery instructions](research/operations.md#when-the-atlas-file-is-busy) · [Python exercise](research/learning.md#121-was-the-update-in-time).

**Stage 120 · [What if the wind turns?](research/direction.md)** Open **Wind outlook → Upwind** to see when a one-step compass turn changes the shoreline comparison. In 596 autumn station hours with both winds at least 5 mph, the forecast matched the reported sector 37% of the time. Counting the sectors on either side raised that to 77%. [Python exercise](research/learning.md#120-how-close-are-two-compass-directions).

**Stage 119 · [When both forecasts favor moving, does the drive fit?](research/drive_maps.md)** The atlas now checks two mapped distances against the shorter wind limit. In a five-day beach replay, 13 of 24 moves cleared the earlier forecast, both road tests and a 3 PM setup. Those 13 proposals covered four drives. [Python exercise](research/learning.md#119-where-did-the-moves-drop-out).

**Stage 118 · [When did the last update fail?](research/operations.md#when-did-the-last-update-fail)** Forecast details now distinguish a failed update from the last complete download. Check the time at camp and see whether the browser can retry the same run or needs a fresh set. [Python exercise](research/learning.md#118-can-i-resume-the-download).

**Stage 117 · [Saved wind at your current camp](research/operations.md#saved-wind-at-your-current-camp)**. If an update fails or the last run gets old, open the saved chart at the camp’s local hour. The chart shows the forecast age and marks the data for reference only. Record a wind check-in without changing the saved plan. [Python exercise](research/learning.md#117-which-1-am-is-in-the-saved-forecast).

**Stage 116 · [When does the drive cost the extra hours?](research/outing_road.md)** Delaying setup from 9 AM to 5 PM erased 415 of 931 gains in a five-day forecast replay. The atlas now shows when the extra time runs out and lets you inspect two road tests between listed camps. [Python exercise](research/learning.md#116-how-many-early-gains-survive-setup).

**Stage 115 · [Compare five days from a private pin](research/operations.md#comparing-five-days-from-a-private-pin)**. Choose a listed camp to see how many comfortable hours and two-hour outings you could get after the drive. Try an arrival time or leave it open. Your current camp and saved decision stay in place. [Python exercise](research/learning.md#115-does-a-later-arrival-cost-a-whole-outing).

**Stage 114 · [Record a wind meter reading](research/operations.md#recording-a-meter-reading)**. Optionally add a reading to a wind check-in at a listed camp or private pin. The offline log keeps the original units and tells you whether the average fits inside the forecast hour. [Python exercise](research/learning.md#114-does-the-whole-meter-reading-fit-in-the-hour).

**Stage 113 · [Check in at your own camp](research/operations.md#checking-in-at-a-private-pin)**. Save how the wind feels directly from a private camp pin, even offline. The log uses only that pin’s earlier forecast and keeps different spots separate after a move. [Python exercise](research/learning.md#113-which-check-ins-count-after-a-pin-moves).

**Stage 112 · [Can we spot a windy day?](research/day_flag.md)** At six stations, the raw speed forecast caught 13 of 30 days with at least one reading over 9 mph in every daytime hour. Eleven of the 17 misses came from Cabo Pulmo. The models remain experimental. [Station chart](research/summary/day_flag.svg) · [Python exercise](research/learning.md#112-where-did-the-improvement-come-from).

**Stage 111 · [Spot a windy day in a longer stay](research/operations.md#days-below-80)**. Multi-day picks now flag dates when no daytime hour reaches 80. Expand the camp and tap a gust to see the peak hour. In a [five-day replay](research/low_days.md), 57 of 186 top free beach picks displaying 80 or higher had at least one such date. [Python exercise](research/learning.md#111-can-a-strong-average-hide-a-windy-day).

**Stage 110 · [Same forecast as your camp](research/operations.md#other-camps-with-the-same-forecast)**. A top pick can share every forecast hour with your current camp. The atlas now flags this on the card. Expand the camp to compare water upwind of the two pins. The [three-pair study](research/peer.md) found that different distances gave different answers. [Python exercise](research/learning.md#110-do-the-same-hours-stand-out).

**Stage 109 · [Search this area](research/operations.md#searching-the-map-view)**. Pan or zoom, then tap the map button to rank camps in view. Your search stays put until you update or clear it. In a [free beach replay](research/map_area.md), 17 of 32 phone views at 8× had a local option even though all three broad picks were off-screen. [Python exercise](research/learning.md#109-what-can-a-map-search-recover).

**Stage 108 · Where did the morning reports go?** La Paz matched every study hour from 20 through 23 UTC but only three of ten mornings at 16 UTC. The [station audit](research/fit_gaps.md) traced 15 missing hours to seven breaks in the reports. [Daily calendar](research/summary/fit_lapaz.svg) · [Python exercise](research/learning.md#108-can-a-recent-station-miss-the-morning).

**Stage 107 · Update a paused plan**. Open [Review plan → Update wind](research/operations.md#updating-a-paused-plan) to refresh the forecast without leaving a saved decision. A [late December update](research/reconnect.md) carried a warning even after 9 AM. The update screen now shows that warning before you return to the plan. [Python exercise](research/learning.md#107-when-was-the-forecast-actually-available).

**Stage 106 · Is the drive still worth it this morning?** Open [Check before leaving](research/operations.md#morning-daytime-check) while all eight daytime hours are ahead at both camps. A newer forecast can show why the drive falls short even if it still offers extra time outside. Only 10 of 29 moves within 100 km had a usable 8 AM update in the [December replay](research/daybreak.md). [Python exercise](research/learning.md#106-when-can-extra-hours-hide-a-poor-drive).

**Stage 105 · Why stay here?** Tap [Why?](research/operations.md#why-stay-here) beside a stay preview to see the leading alternative, how each day changes and which checks the drive missed. In a [five-day replay](research/stay.md), 83 of 403 stays had an alternative offering at least five extra comfortable hours after noon setup. [Figure](research/summary/stay.svg) · [Python exercise](research/learning.md#105-how-often-do-extra-hours-change-the-plan).

**Stage 104 · When is it worth leaving a usually calmer spot?** In a [station study](research/reversals.md), raw IFS caught the one week and pair where moving gained a noon outing. Ten other moves lost outings and four tied. The atlas keeps its existing relocation rules. [Figure](research/summary/reversals.svg) · [Python exercise](research/learning.md#104-what-did-it-cost-to-catch-one-good-move).

**Stage 103 · Would the drive leave time outside?** Expand another camp and choose [Compare with staying](research/operations.md#comparing-an-outing-with-staying). Try a setup time and check how many days offer two comfortable hours at the time you want. A [station replay](research/outing.md) found that planning for noon helped in one period and hurt in another. [Figure](research/summary/outing.svg) · [Python exercise](research/learning.md#103-what-if-we-have-to-start-at-noon).

**Stage 102 · Wind picks near your camp**. Set a current camp and tap [Near my camp](research/operations.md#searching-near-a-camp) beside the top picks. All three cards were over 100 km away in 342 of 512 unrestricted searches. The radius brings local options into view while leaving saved plans alone. [Replay](research/pick_distance.md) · [Figure](research/summary/pick_distance.svg) · [Python exercise](research/learning.md#102-how-many-first-picks-are-within-reach).

**Stage 101 · Would two calm hours survive another forecast?** Open [Compare forecasts](research/operations.md#comparing-daytime-hours) on a camp’s wind chart to see the hours both runs favor. Requiring agreement would have removed 30 starts that still passed at the next update and 27 that fell short. [Replay](research/hour_agreement.md) · [Figure](research/summary/hour_agreement.svg) · [Python exercise](research/learning.md#101-can-a-better-percentage-leave-fewer-options).

**Stage 100 · How precise is a calm afternoon five days away?** Open circles on the chart show model steps. **≈** in the hourly table marks values between them. Changing how the gaps were filled changed three of 512 five-day decisions in the [December replay](research/steps.md). [Example](research/summary/steps.svg) · [Python exercise](research/learning.md#100-how-can-a-curve-change-a-comfort-score).

**Stage 99 · What does a 2 AM gust forecast mean?** The [timing check](research/gust_timing.md) found 169 of 816 overnight picks that contradicted a fixed three-hour interpretation. The atlas shows the forecast hour and indicates ties. [Diagram](research/summary/gust_clock.svg) · [Python exercise](research/learning.md#99-can-a-peak-stand-alone).

**Stage 98 · Today and tonight at camp**. Open [Camp forecast](research/operations.md#wind-at-the-current-camp) to see how many full daytime hours still score 80+, the longest stretch and the strongest overnight gust forecast. Tap either time to inspect the chart. [Python exercise](research/learning.md#98-are-there-two-whole-hours-left).

**Stage 97 · Change the drive on Tuesday?** In a [five-week station replay](research/drive_update.md), Monday and Tuesday each suggested 14 moves. Only 13 overlapped. A new drive cost 21 equivalent hours of calmer wind. Results changed with a station-specific correction. [Figure](research/summary/drive_update.svg) · [Python exercise](research/learning.md#97-can-two-forecasts-suggest-the-same-number-of-moves-and-disagree).

**Stage 96 · Starred picks on the map**. Tap [★ Starred](research/operations.md#birding-and-regional-guide-picks) beside **Pins** on a phone or **★ Starred only** on a wide screen. The map keeps its position. Open [private forecasts](research/operations.md#private-pins-and-verification-photos) now keep the selected hour across updates and local midnight. [Python exercise](research/learning.md#96-which-column-is-saturday).

**Stage 95 · How far and how late?** A move preview now shows the one-way road limit and setup time that [both forecasts support](research/operations.md#did-the-previous-forecast-agree). With setup unknown, compare the early and late gains side by side. [December replay](research/agreement.md) · [Python exercise](research/learning.md#95-how-late-can-we-set-up).

**Stage 94 · Does the forecast week matter?** Matching each forecast to the right week improved hourly predictions for four station pairs. The [five-day travel comparison](research/week_match.md) improved for two, got worse for one and stayed the same for one. [Figure](research/summary/week_match.svg) · [Python exercise](research/learning.md#94-would-the-wrong-week-change-the-decision).

**Stage 93 · How much of the drive is unpaved?** Open the [road comparison](research/operations.md#compare-road-surfaces) to see the shortest option beside one with less marked unpaved road. In 15 of 24 free-beach comparisons, the second option added at least 1 km of unknown surface. [December results](research/surfaces.md) · [Python exercise](research/learning.md#93-does-less-unpaved-road-mean-more-pavement).

**Stage 92 · Winter training coverage**. The [station check](research/fit_coverage.md) found 420 matches in 432 elapsed hours. At La Paz, just three of nine days matched at 16 UTC. [Coverage chart](research/summary/fit_hours.svg) · [Python exercise](research/learning.md#92-can-one-missing-hour-cost-a-station).

**Stage 91 · Which tab has newer wind?** [Opening an updated atlas](research/operations.md#opening-a-newer-atlas-file) can now pause an older tab before you save a trip. Your map view and existing plan stay in place. [File transfer check](research/shared_wind.md#opening-a-replacement-file) · [Python exercise](research/learning.md#91-which-tab-has-newer-wind).

**Stage 90 · Was the file ready?** The builder now verifies the installed HTML and keeps a [private build history](research/operations.md#checking-the-local-build). Check which updates reached the local file before a deadline. [December evidence](research/atlas_history.md) · [Python exercise](research/learning.md#90-was-the-file-ready).

**Stage 89 · Checking a morning drive**. On the travel date, open **Check before leaving → Compare forecasts** to see [how much of the change comes from the new wind forecast](research/operations.md#why-the-gain-changed) and how much comes from hours that have passed. [Morning replay](research/morning.md) · [Python exercise](research/learning.md#89-why-did-the-gain-stay-the-same).

**Stage 88 · Arriving early**. Select your destination as your current camp to see the [peak gust before saved checks begin](research/operations.md#wind-before-saved-checks). Open the plan to see when comfort first falls below 80 for two hours in a row. [December replay](research/early_wind.md) · [Python exercise](research/learning.md#88-what-happens-after-4-pm).

**Stage 87 · At the saved destination**. Open a saved move and choose **Set as current camp**. The [arrival view](research/operations.md#after-a-move) drops the drive check, keeps the original comparison and warnings, and opens today's forecast at that camp. [Try matching a camp in Python](research/learning.md#87-are-we-at-the-saved-destination).

**Stage 86 · Field pins and photos**. Use [Pins](research/operations.md#private-pins-and-verification-photos) to save a private campsite and request wind. A visit photo is required to verify a private camp or water stop. [Camp leads](research/operations.md#area-check) now show satellite views and disappear when a camp falls inside their radius. Select **★ Starred only** on the map for regional camping, diving and birding picks.

**Stage 85 · How does the wind feel?** Use [Wind check-in](research/operations.md#wind-check-ins) to record comfort and shelter at camp. The private log pairs a report with a forecast that arrived before the hour when possible. [Replay December coverage](research/checkin_coverage.md) or [try the timing rule in Python](research/learning.md#85-which-forecast-came-first).

**Stage 84 · Can we stay overnight?** Look for **Access note** in [Area check](research/operations.md#area-check) for reports of paid stays, gates or boundaries. Read the notes offline and open the sources when connected. [Try changing the search radius in Python](research/learning.md#84-what-does-a-nearby-pin-tell-us).

**Stage 83 · Check a camping area**. Open the [area details](research/operations.md#area-check) on a private camp lead. A compass shows where wind from the same direction could cross mostly land at one spot and mostly water at another. [Try two shoreline maps in Python](research/learning.md#83-do-both-maps-agree-about-the-same-spots).

**Stage 82 · One forecast across open tabs**. [Shared wind updates](research/operations.md#using-more-than-one-tab) pause an outdated comparison before you can save it. In a [December replay](research/shared_wind.md), four previews changed destinations, while 73 others prompted a wind review at the same camp. [Compare the decisions in Python](research/learning.md#82-would-the-other-tab-suggest-the-same-camp).

**Stage 81 · Has our time outside changed?** [Check before leaving](research/operations.md#what-is-left-after-the-drive) to compare saved and updated start times after setup. A [station replay](research/start_update.md) found two better times among five failed first choices with another time available. [Count gains and losses in Python](research/learning.md#81-would-we-keep-the-time).

**Stage 80 · Retry an interrupted wind update**. [Reopen the atlas and retry](research/operations.md#updating-wind-on-the-road) after a connection drop. The browser can reuse checked groups from the same run. In [16 offline replays](research/operations.md#how-much-did-a-retry-request) it recovered every forecast after a simulated interruption. [Measure the retry in Python](research/learning.md#80-how-much-do-we-download-again).

**Stage 79 · Places to explore**. [Camp leads and water points](research/operations.md#unverified-camp-leads-and-water-points) are optional offline layers. Explore a group or inspect its reported radius without changing your saved plan. [Check the two exports in Python](research/learning.md#79-are-these-the-same-points).

**Stage 78 · When to start**. Open [**2h starts**](research/operations.md#what-is-left-after-the-drive) to see every whole hour when you could start two comfortable hours outside. In a [station comparison](research/two_hours.md), four days with a windy first choice had a better time later in the same forecast stretch. [Check which moves changed in Python](research/learning.md#78-did-we-change-our-minds).

**Stage 77 · Time outside**. Compare [the longest comfortable stretch at each camp](research/operations.md#what-is-left-after-the-drive) after setup. One [five-day forecast](research/stretches.md) offered 11 extra hours by moving but one fewer day with two hours in a row. [Check the next forecast in Python](research/learning.md#77-would-we-gain-a-day-outside).

**Stage 76 · What if both forecasts are off?** See how a move holds up if it is 1 mph calmer here and 1 mph windier there. In a [station replay](research/split_wind.md), skipping moves that failed this check would have avoided two losses at noon and missed a gain of nearly eight hours. [Try different setup times in Python](research/learning.md#76-what-would-we-give-up-by-staying).

**Stage 75 · Compare the drives**. When more than one camp qualifies, [see both road tests for each drive](research/operations.md#compare-another-drive). The atlas flags cases where every drive exceeds its cutoff under the stricter test. [When did a backup still work?](research/backup.md) · [Check the follow-up counts in Python](research/learning.md#75-did-a-backup-still-qualify).

**Stage 74 · How far is the drive?** [Compare road distances](research/operations.md#compare-road-surfaces) on the same coast as well as across the peninsula. In a [five-day replay](research/reach.md), 21 of 25 free beach picks inside a 100 km radius exceeded 100 km in the stricter road test. Nineteen of those longer drives still passed the wind cutoff. [Try the calculation in Python](research/learning.md#74-which-limit-did-the-drive-exceed).

**Stage 73 · Check parking before moving**. Open the destination images in a drive comparison. After you rule out the last qualifying free drive, you can [compare a paid beach](research/operations.md#a-paid-beach-backup) when one qualifies. The saved plan stays in place. [What changed in 512 free beach searches?](research/parking.md)

**Stage 72 · Explore a region**. Find [birding trips and regional guide picks](research/operations.md#birding-and-regional-guide-picks) on the map. Open campsite details for a dated satellite view, ground photos where verified and links to local galleries. [How the stars work](research/outings.md) · [Count independent recommendations in Python](research/learning.md#72-when-does-a-regional-star-depend-on-one-guide).

**Stage 71 · When the maps disagree**. [Compare shorelines](research/operations.md#compare-the-upwind-shoreline) on the local road map and see when the ocean estimate depends on the map. Eight pins switched sides. The [autumn station comparison](research/shore_pair.md) found no change to the 40 noon decisions. [Explore the counts in Python](research/learning.md#71-how-often-do-the-maps-disagree).

**Stage 70 · Keep your place after a nearby search**. [Clear the radius](research/operations.md#pan-and-zoom) to bring back the other camps while keeping the map centered and zoomed where you left it. Choose **Fit** to see all matching camps.

**Stage 69 · What lies upwind?** In the hourly forecast, [compare the shoreline](research/operations.md#compare-the-upwind-shoreline) at a camp pin and its model point. The difference made [autumn predictions](research/upwind.md) less accurate overall, so it stays out of scores and trip advice. [Compare the moves in Python](research/learning.md#69-do-two-models-recommend-the-same-moves).

**Stage 68 · Explore beyond a selected camp**. [Pan and zoom](research/operations.md#pan-and-zoom) without selecting town text or jumping back to the pin. Pinch or double-click to zoom at the pointer. The zoom buttons keep the view centered where you left it.

**Stage 67 · Would you still cross the peninsula?** Under **Review & save**, [compare the distance cutoff with two road surface assumptions](research/operations.md#compare-road-surfaces). In the [five-day replay](research/crossing.md), limiting unpaved rural roads put two of 20 cross-coast picks over the cutoff. Both concerned the same drive. [Explore the counts in Python](research/learning.md#67-when-does-road-surface-change-the-answer).

**Stage 66 · Update wind on the road**. When a new forecast is due, [update it in the browser](research/operations.md#updating-wind-on-the-road) without a computer. The map still opens offline. A [December replay](research/daylight_gap.md) found that one interruption accounted for over 90% of missing daytime coverage in both states. [Try a morning check in Python](research/learning.md#66-when-would-a-manual-download-help).

**Stage 65 · Which forecasts went unchecked?** A saved plan now shows its most recent [gap in wind checks](research/operations.md#missing-campsite-forecasts). A separate historical archive recovered nine missing runs for the [December study](research/cache.md) while preserving the original decisions and receipt times. [See the timeline](research/summary/cache_timeline.svg) or [compare the samples in Python](research/learning.md#65-what-did-the-cache-miss).

**Stage 64 · Did the previous forecast agree?** Open [Review & save](research/operations.md#did-the-previous-forecast-agree) to compare two forecasts for the same drive and dates. In the [five-day replay](research/repeat.md), requiring agreement would have discarded two moves that still qualified a forecast later. [Explore the trade-off in Python](research/learning.md#64-what-would-we-miss-by-waiting-for-agreement).

**Stage 63 · How much longer could the drive be?** Set your current camp and expand another camp to see any [dated road report](research/operations.md#check-the-road-distance) for that drive. Enter a one-way estimate to see how many kilometres you have to spare. In [one forecast replay](research/road_margin.md), 25 extra kilometres changed two of 21 wind picks to stays. [Count the affected drives in Python](research/learning.md#63-how-many-drives-would-a-detour-change).

**Stage 62 · Resupply towns and dive centers**. The [offline map](research/operations.md#resupply-towns-and-dive-centers) has two optional layers. Hover or tap for a town name, open a group of dive centers or find one by name. Read the [coverage notes](research/places.md) or [count places in Python](research/learning.md#62-how-many-places-does-a-marker-represent).

**Stage 61 · Which beaches are in the comparison?** New trip previews follow the fee filter you choose. The default still checks free camps. Two more paid beach options are available on the northern Gulf. In a [paired replay](research/gulf.md), correcting the filter gave five starts a first comparison. The two additions changed four stays into wind picks across 630 overlapping searches. [Separate the effects in Python](research/learning.md#61-did-the-filter-or-the-camp-list-change-the-decision).

**Stage 60 · Which entrance?** A new [access alert](research/operations.md#access-alerts) stays beside the drive estimate when a camp needs a specific check. In a [comparison of three map references](research/entry.md), the choice of point affected whether a distance was available. Only one wind comparison crossed its cutoff, and rounding changed that result. [Explore it in Python](research/learning.md#60-what-changes-when-the-pin-moves).

**Stage 59 · Check the crossing**. The [atlas](research/operations.md#check-the-road-distance) now flags opposite-coast wind picks when only the shortcut test finds a link. In a [separate national map comparison](research/rnc.md), five wider choices across three drives missed their cutoff after limiting unpaved roads to the approaches. [See the chart](research/summary/rnc.svg) or [try the counts in Python](research/learning.md#59-how-many-drives-change-when-you-avoid-unpaved-roads).

**Stage 58 · What if no free beach matches?** Select **See options** to [compare a wider radius with nearby alternatives](research/operations.md#when-no-camp-matches). Each choice shows its leading camp, fee, coast, direct distance and whether the wind gain justifies checking the drive. In [one replay](research/offers.md), only the local change helped in eight cases. [Count searches and drives in Python](research/learning.md#58-how-many-searches-favored-a-move).

**Stage 57 · Is there another beach nearby?** The atlas now includes one more reported free beach and two paid backups. [Local maps](research/operations.md#roads-near-a-camp) flag pins with only tracks or no mapped roads nearby. [See which searches improved](research/beach_change.md) or [try the counts in Python](research/learning.md#57-which-searches-gained-a-first-alternative).

**Stage 56 · What could a portable weather station add?** In a [five-week replay](research/sensor.md), correcting only the starting camp found six of nine three-hour gains. The forecast alone found two. All five newly detected gains came from one starting station. [Compare calls and misses in Python](research/learning.md#56-would-a-sensor-help-us-stay-put). The atlas keeps its current forecasts.

**Stage 55 · Match the list to the map**. Choose [Highest score](research/operations.md#top-wind-picks) to see numbered picks first within each tied score. Locations marked **Short stop**, **Ask host** or **On hold** remain searchable. [Try the tie in Python](research/learning.md#55-why-did-two-100s-sort-differently).

**Stage 54 · How late can we set up?** On departure day, open [Check before leaving](research/operations.md#check-before-leaving) and try a setup time. In [one weekend forecast](research/departure_study.md), moving gained three comfortable hours at noon and none at 3 PM. Trying a time leaves the saved plan unchanged. [Compare the two times in Python](research/learning.md#54-what-changed-between-noon-and-3-pm).

**Stage 53 · Plan for the dates you picked**. Choose a weekend under **Later stays**. The [drive comparison](research/operations.md#compare-departure-dates) uses those dates, and a saved move checks earlier days at your current camp. In [184 Tuesday comparisons](research/window_study.md), using Wednesday–Friday instead of Friday–Sunday changed 20 stay or move decisions. [Explore the counts in Python](research/learning.md#53-how-many-weekend-decisions-changed).

**Stage 52 · Does lower hourly error help choose a drive?** In [two more weeks of station comparisons](research/local_hours.md), the model with the lowest hourly error missed all four clear five-hour gains after noon setup. Raw IFS found three and flagged three trips that fell short. [Try the Python example](research/learning.md#52-which-model-would-you-drive-on). The atlas keeps its current rules.

**Stage 51 · How much time would the drive buy?** Enter road distance and setup time beside the [comfortable hours comparison](research/operations.md#what-is-left-after-the-drive). Expand the gain to compare running totals by evening. In an [autumn replay](research/lead_study.md), 13 of 27 five-day proposals with noon setup took more than one day to pull ahead. [Explore the timing in Python](research/learning.md#51-when-would-moving-put-us-ahead).

**Stage 50 · When does the forecast need an update?** [Update help](research/operations.md#checking-a-saved-forecast) shows when comparisons will pause in local time. On phones a new preview stays below the saved decision. In the [missed-check replay](research/delay_study.md), 39 of 63 five-day plans with follow-up got another warning before the original windy period. [Count how many covered the same hours](research/learning.md#50-how-much-notice-survives-a-missed-check).

**Stage 49 · Has the wind shifted to different hours?** Open [Review plan](research/operations.md#reading-a-wind-warning) for an additional period of deteriorating wind and the original warning. In one [autumn replay](research/warning_study.md), the hours needing review shifted from 2–4 AM to 4–6 AM. [Explore why an average can hide the difference](research/learning.md#49-what-can-a-two-hour-average-hide).

**Stage 48 · Adjust a nearby search from the list**. On phones, change the [search center or radius](research/operations.md#searching-near-a-camp) above the results. In [Loreto](research/loreto.md) the choice of station reversed whether a wind adjustment helped on the same 104 hours. [Compare the two stations in Python](research/learning.md#48-can-the-station-change-the-answer).

**Stage 47 · Which wind differences persist?** The [La Paz reporting audit](research/reporting.md) traced 366 airport reports to their wind codes. With readings on either side of 149 matches, 34 gaps stayed at least 2 mph in the same direction under both rounding and timing changes. [Explore how rounding can change the winning model](research/learning.md#47-can-rounding-change-the-winning-model).

**Stage 46 · Can the forecast tell two camps apart?** Expand a location to [see other camps with the same forecast](research/operations.md#other-camps-with-the-same-forecast). In [La Paz](research/shared_cell.md), two stations sharing a forecast reported winds at least 2 mph apart in 79 of 151 matches. Terrain features missed those gaps. [Check how reporting precision affects the comparison](research/learning.md#46-when-does-a-reporting-increment-matter).

**Stage 45 · Two beaches, one forecast**. [Compare both drives](research/operations.md#compare-another-drive) when two candidates share the same wind outlook. In a [study of four reported overnight positions](research/overnights.md), three changed the coordinates requested and none changed the returned model point. [Check the denominators in Python](research/learning.md#45-does-a-new-request-mean-a-new-forecast).

**Stage 44.1 · Why drive somewhere else?** With a current camp set, open **Menu → How picks work** to see [how the first wind pick fits the trip](research/operations.md#why-can-the-first-wind-pick-differ-from-the-suggested-drive). The preview shows its dates and opens camps hidden by map filters.

**Stage 44 · Roads near the pin**. Inspect [local roads at either camp](research/operations.md#roads-near-a-camp) offline. Two area pins accounted for all the [forecast request changes](research/approaches.md) in a road proximity test. [Explore repeated trips in Python](research/learning.md#44-how-many-trips-depend-on-the-same-pins).

**Stage 43 · Is the drive too long?** A [detour caution](research/operations.md#check-the-road-distance) highlights wind picks worth checking against a real road distance. In an [autumn replay](research/shortcuts.md), five of 27 five-day first picks exceeded the distance cutoff even with optimistic shortcuts. [Explore stay length in Python](research/learning.md#43-would-a-longer-stay-change-the-drive).

**Stage 42 · When might the wind pick up?** Open [Camp forecast](research/operations.md#wind-at-the-current-camp) for the first dip in daytime comfort and the next calmer stretch. In an [autumn station replay](research/spells.md), unadjusted IFS timed nine of 33 observed starts within one hour. [Compare misses and false calls in Python](research/learning.md#42-when-did-the-wind-pick-up).

**Stage 41 · Five days at a glance**. Set a current camp for a [stay or move comparison](research/operations.md#stable-relocation-plans). Explore three wind picks beside a larger [offline road map](research/roads.md#displaying-roads-in-the-atlas). Expand a location for the week, then open **See more** for hourly scores, wind direction and gusts.

**Stage 40 · Can we observe both ends of a move?** The [observation study](research/observation_gaps.md) found no qualifying pair among 84 autumn wind choices under the 10 km and matched forecast point rule. [Recheck the counts in Python](research/learning.md#41-can-we-observe-both-ends-of-a-drive).

<details>
<summary>Earlier releases · stages 13–39</summary>

**Stage 39 · Which drive leaves more time outside?** [Compare another drive](research/operations.md#compare-another-drive) shows each camp’s gain over staying after setup. Each uses its own travel estimates. The [road study](research/road_choices.md) found only two connected trips among 15 distinct wind choices on the screened network without tracks. [Check the counts in Python](research/learning.md#40-how-many-drives-can-we-compare).

**Stage 38 · Is the drive still worth it?** [Test a road distance or setup time](research/operations.md#testing-a-saved-drive) without replacing a saved move. If the forecast has changed, see what changed the verdict. In an [autumn replay](research/trip_trial.md), two of 17 moves passed each change on its own but fell short when the changes were combined. [Try the comparison in Python](research/learning.md#39-what-changed-the-drive).

**Stage 37 · Can the forecast tell these beaches apart?** [Near a camp](research/operations.md#counting-forecast-points) counts distinct forecast points and flags camps on the opposite coast. At 100 km, 20 of 27 searches found multiple free beach leads. Only 17 had more than one forecast point. [Explore the comparison](research/nearby.md) or [check the numbers in Python](research/learning.md#38-how-many-nearby-camps-have-different-forecasts).

**Stage 36 · Which beaches are close enough to consider?** Choose [Near a camp](research/operations.md#searching-near-a-camp) to limit the map and wind picks to a straight-line radius. In an [autumn replay](research/local_picks.md), the early favorite lost first place and came back in 20 of 56 searches. [Count the reversals in Python](research/learning.md#37-how-often-did-the-first-pick-come-back).

**Stage 35 · Which beach looks best for the whole stay?** [Top wind picks](research/operations.md#comparing-a-whole-stay) compares one to seven full days. See each camp's average scores, comfortable daytime hours and lowest day. In one forecast, the leading free beach for Sunday offered 12 comfortable hours through Tuesday. The three-day pick offered 20. [Explore the difference in Python](research/learning.md#36-does-the-first-day-pick-still-win).

**Stage 34 · Which wind reading was available?** The [offline audit](research/operations.md#checking-observation-history) checks each stored observation and correction against the original downloads. It also checks that stations with unresolved locations stay out of geographic analysis. [Try a late correction in Python](research/learning.md#35-which-reading-was-available).

**Stage 33 · Would the wind advantage last?** In a [station study](research/sampling.md), checking six readings per hour kept the same location ahead in all 14 complete comparisons. Three leads crossed the three-hour threshold. [Compare the forecasts](research/summary/sampling.svg) or [explore the counts in Python](research/learning.md#34-did-the-three-hour-lead-hold).

**Stage 32 · How early would we need to arrive?** When a move depends on early setup, the [planner](research/operations.md#what-is-left-after-the-drive) shows the latest qualifying hour beside the decision. **Check before leaving** compares the saved and updated times for the same trip. [Try a two-day drive in Python](research/learning.md#33-how-late-can-we-set-up).

**Stage 31 · Which camps tie for the best score?** Open the [tie below the picks](research/operations.md#when-camps-tie) to see every camp sharing the top displayed score. The atlas groups camps that share one forecast point. In one seven-day outlook, seven camps tied for first on the same day. [Count the ties in Python](research/learning.md#32-how-many-camps-share-the-top-score).

**Stage 30 · Are there free beach camps in this search?** The [free beach count](research/operations.md#finding-beach-camps) follows your map filters. When it reaches zero, you can include approximate pins or check beaches with other fees where available. A new review of one existing area gave two more starting camps a comparison within 100 km. Both favored staying. [Explore the counts in Python](research/learning.md#31-how-many-starting-camps-gained-a-comparison).

**Stage 29 · Do the stored winds match the downloads?** The [offline archive audit](research/operations.md#checking-forecast-values) compares every accepted forecast row with the original response, including the station, grid point and target time. [Try changing a single value in Python](research/learning.md#30-can-a-wind-change-without-changing-the-row-count).

**Stage 28 · What did we plan before the update failed?** Open **Review plan** for the [saved dates and camps](research/operations.md#reading-a-saved-plan-offline). **Notes** opens each camp's access details. The original scores stay folded away during review. **Forecast details** explains how to recover when the atlas can't compare camps. [Try a travel day across two time zones](research/learning.md#29-when-does-the-drive-check-end).

**Stage 27 · Did the forecast finish arriving?** The [archive check](research/operations.md#incomplete-forecast-history) groups missing hours across stations and shows when the same forecast was later accepted. The collector still requires a complete run. [Try a partial forecast in Python](research/learning.md#28-did-all-stations-lose-the-same-hours).

**Stage 26 · Would terrain break a forecast tie?** In an [Ensenada simulation](research/contrast.md), two corrections favored the same site for 15 of 16 wind directions at 10 mph. Only five kept that choice when we varied the positions and direction. All five required extrapolation somewhere in the test. The atlas still excludes same-cell moves. [See the figure](research/summary/contrast.svg) or [try the Python exercise](research/learning.md#27-when-do-two-models-agree-outside-their-training-range).

**Stage 25 · Is this forecast still useful?** Open the [forecast age](research/operations.md#checking-a-saved-forecast) at the top of the atlas. After 18 hours a newer run may be available. At 24 hours the atlas pauses rankings and new plans. Returning to a sleeping tab checks the clock again. The map and your saved decision remain available offline. [Try a late download in Python](research/learning.md#26-how-old-is-a-forecast-downloaded-an-hour-ago).

**Stage 24 · Which station is this?** The [coastal metadata check](research/coastal_identity.md) found two positions 503 km apart for the San Quintín weather channel. That changes which stations count as nearby. Ensenada's position agrees across the reviewed pages, but measurement details and reuse terms still need confirmation. [Compare the three entries in Python](research/learning.md#25-is-a-missing-location-a-match).

**Stage 23 · How often does a second drive hold up?** In the [autumn replay](research/drive_study.md), 17 Monday comparisons favored moving within 100 km. Four had another wind-qualified camp. With a hypothetical 50 km detour and noon setup, two had a passing second drive. One still qualified in the next forecast. [See the figure](research/summary/drives.svg) or [try the Python exercise](research/learning.md#24-would-another-drive-still-qualify). The camper still chooses whether to compare another drive.

**Stage 22 · What if the best wind means a difficult drive?** Ruling out a drive still favors staying. Open [Compare another drive](research/operations.md#compare-another-drive) to check a different camp that clears the wind tests. Each trip keeps its own road distance and setup time while you compare. Your saved plan changes only when you save again. [Try two drives in Python](research/learning.md#23-which-drive-is-worth-taking).

**Stage 21 · Is the archive caught up?** Run `python research/inspect_archive.py --check` to [see what is due now](research/operations.md#is-collection-due). The last attempt can show zero backlog even after more forecasts become available. The offline check lists the next batch, any remaining cycles, pending observation requests and the next eligibility time. [Try the timing example in Python](research/learning.md#22-when-does-zero-backlog-go-out-of-date).

**Stage 20 · Could Loreto fill a gap in the wind observations?** The [airport study](research/airport_screen.md) matched Loreto airport with Santa Rosalía within five minutes in 410 of 448 daytime slots. Fifteen of 16 three-day windows passed the coverage rule, but just three had all 24 readings. [Compare the two pairs](research/summary/airport_matches.svg) or [explore the missing hours in Python](research/learning.md#21-how-much-wind-data-can-a-passing-window-lack). The study measures availability. Forecast accuracy at these locations is still unknown.

**Stage 19 · When did moving help?** In a [replay of 22 station comparisons](research/move_study.md), the land forecast suggested six moves away from the usually calmer station with a predicted improvement above 2 mph. Five led to more wind. From the other station all four suggested moves helped, but staying missed some wind relief in 16 cases. [See the tradeoff](research/summary/move_study.svg) or [try different margins in Python](research/learning.md#20-what-does-a-stricter-rule-cost). The planner still uses comfort and travel effort.

**Stage 18 · What happens when the connection drops?** The [forecast refresh](research/operations.md#interrupted-forecast-downloads) now keeps validated downloads for the next retry. The atlas can still show the last complete forecast. An offline rebuild keeps new picks and plan checks paused until a complete update arrives. [Try a short Python example](research/learning.md#19-when-is-a-forecast-complete).

**Stage 17 · When is the wind expected to get worse?** Open **Review plan** to see the [exact local hours](research/operations.md#reading-a-wind-warning) that triggered a warning. A newer atlas can show how those hours have changed without dropping the warning or replacing your plan. In the [autumn replay](research/stability.md#did-the-next-check-show-the-same-decline), four of nine warning windows had passed by the next check. [Explore the counts in Python](research/learning.md#18-is-the-same-warning-still-in-the-next-forecast).

**Stage 16 · When can we sit outside?** A stay can still be windy. In **Compare camps**, open [Daytime by hour](research/operations.md#daytime-by-hour) to see the longest comfortable stretch each day at the planned camp. The chart opens automatically when a day has forecast hours left but none reach 80. It accounts for your setup time and preserves the original forecast when you save a plan. [Explore consecutive hours in Python](research/learning.md#17-can-you-count-on-two-hours-outside-together).

**Stage 15 · Can we measure wind differences within one grid cell?** The [coastal archive study](research/coastal_minutes.md) found simultaneous reports in two archive channels in 13 of 16 three-day windows. Two Ensenada catalog positions shared a forecast point in a December check. Checking their instruments and timing comes before comparing winds. [Try the five-minute Python exercise](research/learning.md#16-do-two-stations-report-at-the-same-time).

**Stage 14 · Does the grid point matter?** In the [paired grid study](research/grid_choice.md), the nearest point picked the calmer station in 15 of 22 comparisons, up from 11. The net gain came from two pairs involving La Paz. Simple local hourly averages got 20 right. We kept the current land setting. In a separate simulation with the same camps available, grid selection changed 18 of 161 decisions between staying and moving. [Explore the figure](research/summary/grid_choice.svg) or [reconstruct the decisions in Python](research/learning.md#15-when-do-two-forecasts-agree-on-a-move).

**Stage 13 · What if there’s no other free beach nearby?** You can [watch the current camp](research/operations.md#when-no-camp-matches) or try a wider radius. The planner shows how many camps each change would add. It checks for other free camps nearby before offering paid options. Trying a different search leaves your saved plan intact.

</details>

## Using the atlas

The private atlas has 62 locations, including 32 planning candidates and 16 free beach leads. One operator lists camping as free and 15 leads rely on visitor reports. Only one of the 16 has a site pin. The other pins identify areas where the overnight van space still needs confirmation.

**Can the van get there?** Open a location to check its pin type and access notes. Check the approach and overnight evidence before entering a road distance. If details change after you save a plan, [Review plan](research/operations.md#when-to-review) shows what changed at each affected camp. Wind warnings remain visible during an access review.

**Top wind picks** starts with the next five full days. Choose another window or a single day in one menu. Select your current camp above the picks for a preview. The [relocation planner](research/operations.md#stable-relocation-plans) starts tomorrow and initially compares free camps within 100 km in a straight line. A first comparison uses the selected length for two to seven days or five days for a single-date search. Open **Review & save** for travel estimates and **More options** for departure, direction and alternative camps.

Open **Camp forecast** below your current camp to see windier hours and calmer stretches through the next five full dates. Choosing a day opens the chart and hourly table. This forecast follows your current preferences. Saved-plan alerts still use the settings you saved.

The [road check](research/operations.md#check-the-road-distance) shows how far the Daytime gain would justify driving. Enter a one-way distance in km or rule out this drive. Set the hour you expect to be ready at camp to subtract comfortable hours you would miss. If the remaining gain is too small, the planner recommends staying. The [wind comparison](research/operations.md#what-if-the-wind-is-off-by-2-mph) tries a 2 mph change at one camp or opposite 1 mph changes at both.

Leave the time unknown to compare early and late arrival. There is no automatic routing. **Save plan** keeps the decision through changes in wind rankings. Reload the updated atlas to check for a major forecast decline or changes to the site's access information.

After saving a move, choose **View plan → Check before leaving** to see whether staying has become more appealing in a newer forecast. The [trip check](research/operations.md#check-before-leaving) keeps your original camps, dates and settings.

The [offline road study](research/roads.md) explains why road proximity alone is insufficient for a van trip. Its optional tools test connectivity separately from the operational atlas.

Select a [wind pick](research/operations.md#top-wind-picks) to locate it on the map. Combine **Free beach camps** with **Near a camp** to find beachside leads with reports of no charge within 25 to 300 km of your chosen camp. The search radius uses straight-line distance. Confirm driving time, vehicle access, fees and overnight permission locally.

[Daytime](research/operations.md#wind-comfort) covers 9 AM to 5 PM local time. General gives those hours 75% of the weight by default. Both scores run from 0 to 100, with higher values indicating calmer conditions. **Score settings** previews how changing your wind and gust preferences affects the selected date. Switch to **Wind** to see the forecast in mph. These are provisional preference scores and have yet to be tested against campers' experience.

[Read the study](research/feasibility.md) · [Station coverage](research/summary/coverage.csv) · [Three-day comparisons](research/summary/pairs.csv) · [Baselines](research/summary/baseline.csv) · [Learning companion](research/learning.md) · [Project journal](research/journal.md)

## Current tools

Use Python 3.12 with the standard library. The [collection and atlas guide](research/operations.md) describes the schedule, quality flags, private files and field definitions.

```sh
python research/collect.py
python research/collect.py --verify
python research/sites.py --refresh
```

The first command captures due station data. The second audits the local archive. The last builds `data/sites/index.html` and a GeoJSON file from a private CSV. Only sites marked `forecast_point=rounded` send coordinates rounded to 0.01° to Open-Meteo. The station archive uses public station coordinates. Cloning the repository does not install a schedule or include actual campsites.

**Collection health.** Run `python research/inspect_archive.py` for the current queue plus a read-only walkthrough of forecast availability and observation coverage. The collector retains incomplete station responses separately, logs each attempt and excludes unresolved station locations from geographic analysis. See [recovery and station holds](research/operations.md#recovery-and-station-holds) before interpreting a clean integrity check.

After the first download, run `python research/sites.py` to rebuild from cached data. Open the HTML file directly in a modern browser. Reload it after a refresh. The atlas flags shared model points and shows the distance from each pin to the forecast grid point.

## First result

In eight weeks of autumn 2026, a 9 km forecast had a mean absolute error of **2.90 mph** across 2,638 daytime station observations. For pairs within 200 km, the forecast picked the calmer station **15 out of 32 times** when the predicted difference was below 2 mph. Small differences provide little reason to pack up camp.

This pilot measures wind speeds at selected weather stations. Campsite shelter, winter performance and the benefit of changing locations remain open questions.

In a smaller [comparison using six reports per hour](research/sampling.md), unadjusted IFS predicted a three-hour advantage ten times. Five leads held up. In the other five, the opposite station had more readings at or below 9 mph. The study covers sustained winds only.

## Can terrain tell us which place will be calmer?

In the [autumn experiment](research/exposure.md), a model trained in one region predicted winds in the other. Adding upwind hills and ocean exposure improved three-day choices from **11 to 14 correct out of 22**. Each new winning margin was about 0.3 mph or less. When we left out one coastal station, adding geography reduced the count from four to two out of 11. The atlas still uses the original forecast.

Try the [five-minute Python comparison](research/learning.md#8-do-hills-change-the-choice) with the [public scores](research/summary/exposure.csv). It shows how a model can reduce average wind speed error yet miss which station will be calmer.

The [coastal station screen](research/station_screen.md) found two more candidates in the existing archive. Ensenada supplied enough observations for 48 three-day comparisons with earlier stations. All 48 depend on that one instrument. Santa Rosalía had no qualifying partner within 200 km. The [station exercise](research/learning.md#9-how-many-new-places-do-48-comparisons-represent) shows how to count that overlap.

## Would the next forecast change the plan?

The [decision replay](research/stability.md) used 64 historical forecasts across eight autumn weeks. In 152 simulated comparisons with alternatives, choosing the highest Daytime score changed the selected camp 28 times after 12 hours. A fresh planner comparison changed it nine times. Six proposed moves became stays as conditions at the starting camp improved.

Across all 192 saved scenarios, including those without an alternative, the main twice-daily schedule triggered nine early reviews. Checking once each morning triggered three. The [weekly counts](research/summary/stability.csv) and [Python exercise](research/learning.md#6-how-often-does-a-new-forecast-change-the-choice) show how the forecasts changed. No camper outcomes were observed.

In a [follow-up comparison](research/stability.md#how-much-would-2-mph-matter), 19 of 20 proposed moves fell short in at least one of the two hypothetical wind examples. Only six fell short in the next forecast. Try the [Python exercise](research/learning.md#10-would-a-small-wind-change-undo-the-move) to see why we keep this information separate from warnings.

## Do wind errors cancel between stations?

In the [paired station study](research/paired_errors.md), the raw forecast picked the calmer station in 9 of 16 complete November comparisons. Adding October corrections from both stations got 11 right. Using October wind patterns alone got 15 right. Only three forecast weeks were available, all at previously studied stations. We still need independent evidence before estimating the odds of a better campsite. Try the [Python exercise](research/learning.md#11-when-do-two-forecast-errors-cancel) with the public results.

## Prospective station study

The [winter protocol](research/protocol.md) fixes four training weeks, a week of separation and four test weeks before the first eligible forecast on December 21, 2026. It compares raw IFS with simple corrections and checks whether forecasts detect changes in which station is calmer. There are no winter results yet.

```sh
python research/prospective.py
python research/prospective.py --pilot
```

The first command checks enrollment against the local archive without reading observations. The second replays the earlier autumn study from its private snapshot. See the [worked comparison](research/learning.md#2-does-a-better-wind-estimate-change-the-choice) for the distinction between improved speed estimates and improved choices.

## Run the analysis

The core tools use Python 3.12 and its standard library. The tests use synthetic cases and the public aggregate tables. Some geography and regression tests skip without the [optional research packages](research/exposure.md#reproduce-the-experiment).

```sh
python -m unittest discover -s research -v
node --test research/test_wind.js research/test_planner.js research/test_review.js research/test_stability.js
```

Node.js runs the browser calculation tests and the retrospective decision replay. To collect a snapshot and evaluate the station pilot, run these commands in order. Use a fresh folder for new observations. The 90-day reports roll forward. **Exact reconstruction requires the original December 14 snapshot**, which is stored privately. Fresh reports will eventually lack the study dates. The scoring script is specific to the study period and station roster.

```sh
python research/acquire.py data/pilot obs
python research/acquire.py data/pilot historical
python research/acquire.py data/pilot local
python research/evaluate.py data/pilot data/results
python research/explore.py data/pilot
```

Open `data/pilot/explore.html` offline. Select a station and initialization to compare each daytime hour. The underlying `matched.csv` includes forecast features and observation columns. Keep both files private.

To save a single available forecast for the original pilot panel, use the following command with the desired UTC cycle. The continuous archive uses a separate database and a broader panel.

```sh
python research/acquire.py data/pilot run --run 2026-12-14T12:00
```

Each download has a URL, UTC acquisition time, byte count and SHA-256 digest in a local manifest. The collector reuses matching files. Git tracks only approved source, documentation and summary paths. Keep travel history, private sites and raw provider files outside the public tree.

## Data credits

- Mexico's Servicio Meteorológico Nacional, CONAGUA, and SEMAR via [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php).
- Modified ECMWF forecast data, ECMWF IFS via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Transformations include grid selection, hourly interpolation by the provider, unit conversion, pairing and aggregation.
- Airport observations via the [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/request/download.phtml?network=MX__ASOS).
- The offline map uses [Natural Earth state boundaries](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-1-states-provinces/) at 1:10 million scale.
- The station experiment uses Copernicus DEM GLO-90 and GSHHG shorelines. See the [data credits and spatial conventions](research/exposure.md#data-credits-and-spatial-conventions).

Source-specific terms apply. Raw station reports are excluded pending redistribution review.
