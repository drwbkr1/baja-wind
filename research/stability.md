# How often would we change our minds?

A camper can lose a good afternoon by chasing the best score. A camper can also lose a good afternoon by ignoring a worsening forecast. The [offline replay](stability.py) tests these two problems separately with real forecasts and hypothetical decisions.

**Follow-up.** The [remaining-hours study](warning_study.md) checks whether a later update changes which hours need review. It covers three- and five-day plans with the revised 23-site panel. The original 24-site comparison below remains unchanged.

## Autumn findings

**A new favorite and a warning about the saved camp are different events.** In 152 scenarios with a choice, the highest Daytime camp changed 28 times after 12 hours. Running the full planner again changed the recommendation nine times. Only two scenarios changed under both rules. Neither count measures trips taken or trips saved.

The opening decisions across all 192 scenarios were 132 stays, 20 potential moves and 40 watches. Every initial move still offered some additional comfortable time in the next forecast, before travel. In six cases the starting camp improved enough for a fresh comparison to favor staying. In two others a stay became a potential move. One move switched destinations for an extra 0.8 Daytime points. All nine changes involved a different model cell.

In one case, staying rose from 10 to 21 comfortable hours and moving slipped from 24 to 23. A camper reviewing only the destination would see little reason to reconsider. Checking the starting camp before departure could spare a drive. Offering that check on demand would preserve the preference for quiet updates. The experiment does not establish the value of sending an extra alert.

### How much would 2 mph matter?

In a follow-up, we kept the 20 opening moves from the main replay and tested the [two wind examples](operations.md#what-if-the-wind-is-off-by-2-mph) separately. For every hour of the same three dates, reduce wind and gusts by 2 mph at the starting camp, or increase both by 2 mph at the destination. Keep the original destination even if a different one now looks better. We chose this round number to illustrate how a small change can cross a comfort threshold. We have no calibration for errors at campsites.

| Original move fails a requirement | Moves out of 20 |
|---|---:|
| Calmer starting camp | 19 |
| Windier destination | 16 |
| Both examples separately | 16 |
| At least one example | 19 |
| Next forecast for the same two camps | 6 |

With setup time unknown, a move counts as falling short only if even a 9 AM setup fails. The [weekly table](summary/wind_test.csv) records a separate `arrival_only` count if neither example fails outright but at least one needs an early setup. There were no such cases in this replay. The last column counts moves that failed in at least one example and in Monday's 12 UTC forecast. All six next-forecast shortfalls were in that group. **Thirteen other moves that fell short in an example still passed in the next forecast.**

These 20 camp-weeks represent 19 distinct ordered pairs of forecast cells counted once per week. Several share weather or the same endpoint. The examples shift one camp all day and night while holding the other fixed. Forecast updates can change both camps by different amounts each hour. These counts describe sensitivity to our preferences. They cannot predict a camper's experience or establish the value of cancelling a trip. We kept the comparison optional and the alert rules unchanged.

### When does a move depend on early setup?

**Separate December development check.** We simulated a decision twice on December 15, 2026. The 00 UTC issue arrived at 16:47:34 UTC and the 12 UTC issue at 18:45:19 UTC. Both covered the same upcoming local dates. We used the same reviewed 57-location catalog in both simulations, including updated access evidence. The first run therefore represents a retrospective comparison. Neither forecast supplies observations or evidence of trips taken.

For each of 27 starting camps we tried two to seven days with departure tomorrow, or three to seven days with departure one day later. We crossed those 11 choices with three directions and three fee scopes, using 100 km direct, any coast, default preferences and unknown driving distance and setup time. These are deliberately repeated searches. A trip here means an ordered pair of camps plus the first and last dates at the destination. Distinct pairs of camps can share model points.

| Forecast | Searches | Moves before travel | Needed setup before 5 PM | Distinct trips among those | Camp pairs | Forecast point pairs |
|---|---:|---:|---:|---:|---:|---:|
| 00 UTC | 2,673 | 425 | 79 | 15 | 7 | 5 |
| 12 UTC | 2,673 | 383 | 27 | 8 | 4 | 3 |

The [search totals](summary/setup_windows.csv) count a move as conditional when some setup hours pass but a 5 PM setup misses the required gain. Six searches in each issue had zero or negative gain by 5 PM. We tested 9 AM through 5 PM in one-hour steps for each proposed move. A separate calculation used UTC leads, December local offsets, speeds and gusts to reconstruct the comfortable slots. All 7,272 time choices agreed with the displayed cutoff or passed throughout. All 5,346 original decisions matched the previous version.

We also [checked each of the 425 earlier moves](summary/setup_recheck.csv) against the new forecast **without choosing a different destination**. Of the 79 that originally needed early setup, 68 now passed even at 5 PM, six still depended on setup time and five fell short at every hour. In the other direction, 21 moves that previously passed at 5 PM now needed earlier setup. The six with a cutoff in both issues shifted from 11 AM to noon. They used one pair of forecast points.

In the comparison table, `by_11` means ready by 11 AM at the destination, `through_17` means even 5 PM passed, and `short` includes failures of the wind tests. The warning flag records the separate deterioration check, which takes priority over timing advice. Pair counts can overlap between rows. This one update illustrates why it helps to show a cutoff. It cannot estimate a probability of missing one, verify actual access or justify changing the move thresholds.

### How much does a detour matter?

The [second drive study](drive_study.md) revisits the same forecasts using the later access review. It checks whether a different trip still qualifies after a detour and time lost before setup. The original counts below retain the earlier catalog.

We repeated the 20 opening moves with the same dates, forecast, two camps and unknown setup time. For each proposed drive, round the direct distance up to a whole kilometre, then add 50 or 100 km. Feed each distance separately to the [road check](operations.md#check-the-road-distance). Check the decision against the maximum distance the original Daytime gain allows.

Of 20 moves, 4 fell short with 50 extra km and 12 fell short with 100 extra km. The second count includes all four from the first. Eight moves still qualified with the longer detour. These [weekly counts](summary/detours.csv) cover 19 ordered forecast cell pairs counted once per week. Shared weather and repeated camps limit how much independent evidence we have.

These are illustrative distances chosen to test the existing penalty. We have no observed drive lengths, arrival times or camper ratings in this replay. The experiment shows why a road estimate could matter. It cannot tell us how many drives would actually be worthwhile or what penalty to use.

### How much can campsite evidence change a decision?

We revisited all seven destinations selected by the original 20 moves. We kept approximate pins where the evidence identified only a general area. One approach had conflicting access reports, so we put the camp on hold. At another camp we could not tie a no-fee report to the specific pullout, so we changed its fee to unknown. We kept every original location and forecast in the frozen study.

**Fresh comparisons.** Repeat each opening decision with the revised catalog and identical weather, dates, pins and settings. Restrict the new catalog to the original panel. Eight of 192 scenarios started at the camp now on hold, including two potential moves. These scenarios have no paired decision. Of the 18 moves we could compare, 15 kept the destination, two chose another camp and one became a stay. The other 166 paired cases kept their stay or watch decisions.

**Saved plans.** Apply the revisions after issuing each of the 192 original decisions. A change in the evidence at a monitored camp prompted 73 access reviews. In 57 the differences were confined to access, overnight or fee notes. A text edit can convey important information or simply clarify wording. The planner cannot distinguish those cases. None of the checks replaced the original decision.

Four of nine wind warnings coincided with an access review. In a separate comparison using the same revised data, version `3362765` flagged five wind declines because an access change stopped further wind checks. The updated planner retained all nine. For each of the 1,344 follow-up checks we require the same wind status as in the unedited replay.

The [weekly counts](summary/catalog.csv) measure sensitivity to this particular revision. We deliberately reviewed destinations that appeared often. The same camps recur across weeks, and several origins can share a destination. These figures cannot estimate the frequency of real access problems, establish historical permission or tell us whether anyone made a better trip.

### When did plans ask for a review?

| Simulated use | Plans with an early review out of 192 | Distinct planned cells counted once per week |
|---|---:|---:|
| Each issue after 10 hours, main comparison | 9 | 7 |
| Each issue after 8 hours | 17 | 13 |
| Each issue after 11 hours | 9 | 7 |
| Once each morning | 3 | 2 |

In the main comparison, two reviews occurred on the first update and seven later. All nine came from two consecutive hours of severe deterioration. These were different scenarios from the nine fresh recommendation changes. The 192 scenarios represented 153 distinct planned cells when counted separately each week. All three morning alerts occurred in the final week and also appeared under the main schedule.

The earlier checks added eight reviews. All eight were daytime declines with four hours left in the afternoon. Two hours later only two hours remained, below the three-hour minimum. In seven cases the first update removed at least four comfortable hours without triggering an immediate review. The hour count and the wind score answer different questions.

**Keep the thresholds provisional.** One week accounted for 13 of the 28 Daytime changes. Weather, locations and comparison sets repeat. No observation tells us which plan actually felt better or which of the extra warnings would have been useful.

### Did the next check show the same decline?

**Exploratory follow-up.** We knew the warning counts before this check. Take only the first warning in each plan. Measure the hours from the simulated check to the start of the first affected hour. At the next scheduled opening, compare the exact same hours with the original forecast, using the same camp and preferences. Apply the original test for those hours. A warning elsewhere or later does not count as a repeat.

| Opening schedule | First warnings | Entire interval comparable | Same test met again | Partly elapsed | Fully elapsed | No later check |
|---|---:|---:|---:|---:|---:|---:|
| 10 hours after each run | 9 | 5 | 1 | 0 | 4 | 0 |
| 8 hours | 17 | 5 | 1 | 0 | 9 | 3 |
| 11 hours | 9 | 5 | 1 | 0 | 4 | 0 |
| Mornings at 16 UTC | 3 | 1 | 0 | 0 | 0 | 2 |

In the main 10-hour schedule the warning windows began 1 to 59 hours after the check. Three began outside the 9 AM–5 PM Daytime period. The five comparable intervals represented four distinct planned grid points counted by week. In four of the five scenarios the next forecast fell short of the original warning threshold. The same test still held in one. This is a comparison of forecasts with substantial shared weather and locations. It cannot establish actual conditions, false alarm rates or whether a drive would help. The atlas keeps the original warning and [shows the newer scores separately](operations.md#reading-a-wind-warning).

The [aggregate table](summary/alerts.csv) counts all 192 plans for each schedule. The columns `repeated` and `below_trigger` together give the comparable total. A window still counts in full at the start of its first hour. The remaining outcomes are `partial`, `elapsed` and `last` for a warning at the final opening. The cell counts group by opening week and planned forecast point within each schedule. Do not pool these schedules. Try the [Python exercise](learning.md#18-is-the-same-warning-still-in-the-next-forecast).

## What can a 9 km forecast distinguish here?

The 24 eligible leads used 24 rounded weather points but only 21 distinct IFS cells. The median distance from a catalog pin to the returned grid point was 6.6 km. Four were more than 9 km away, with a maximum of 13.7 km. The provider selected land cells. Some catalog pins represent areas.

| Straight-line distance | Unordered pairs | Pairs sharing one forecast cell |
|---|---:|---:|
| Up to 10 km | 3 | 2 |
| Up to 20 km | 10 | 3 |
| Up to 100 km | 46 | 3 |

The rows are cumulative and precede fee and direction filters. A shared cell cannot resolve a difference in shelter. Separate cells allow a comparison but tell us nothing about its accuracy at the two sites. This small convenience sample supports keeping the atlas's shared-cell exclusion. It cannot estimate how frequently the problem occurs along the whole peninsula.

## Design

This is a retrospective development study. The eight weeks start on Mondays from October 5 through November 23, 2026, within the autumn pilot period. Each week uses eight [ECMWF IFS runs via Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), every 12 hours from Monday 00 UTC through Thursday 12 UTC. All decisions cover Tuesday through Thursday in local time. No winter observations, saved user decisions, travel history or actual trip outcomes enter the replay.

We froze one private catalog and used it for every week. It describes camping leads at the time of this experiment. It cannot establish their historical availability. Each eligible camp takes a turn as the starting point. The default planner allows reported or verified free alternatives up to 100 km away in a straight line. It excludes alternatives in the starting forecast cell. It permits either travel direction and both coasts, leaving setup time unknown and departure on the first date. This measures the initial wind comparison before any travel adjustment. No route is inferred.

### Would a fresh comparison change the destination?

Compare Monday's two model runs. Hold the three dates, settings, eligible alternatives and model points fixed. Count changes in the selected camp under each rule.

* **Highest Daytime** chooses the largest unrounded three-day mean, including the current site. Exact ties favor staying, then the nearer site and then its identifier. This benchmark ignores the General score, travel costs and the size of the advantage.
* **Fresh planner** issues a separate recommendation from the same origin on the second run. A change may be a move becoming a stay, a stay becoming a move or a different destination for a move.
* **Saved plan** inspects the original decision for deterioration. It cannot automatically change the destination. Counting its lack of automatic switches as a performance improvement would be circular. We measure how often it requests review and how often it holds when a fresh comparison would differ.

Compare the first two runs only. Starting a new three-day plan on Tuesday would shift the dates. Watch cases lack an eligible alternative. Exclude them from switches, retain them for deterioration monitoring. The fresh comparisons never replace the plans under review.

### Would the saved plan ask for a review?

The [replay adapter](stability.js) runs the same [hourly scoring](wind.js) and [planner](planner.js) code as the atlas. It simulates access ten hours after each initialization. At each of the seven later runs it checks the original camp choice, settings and remaining hours until the scheduled review at 5 PM Thursday. An alert persists, so we count only its first appearance. The two [review rules](operations.md#stable-relocation-plans) address a large decline across a daytime period or two consecutive severe declines, including overnight hours.

A separate calculation counts the remaining daytime hours scoring at least 80 in each forecast, using identical hours for the two counts. Losing four comfortable hours in the first update is a descriptive half-day check. Crossing the threshold by a fraction can remove hours from the count. This alone need not trigger an alert. For an initial move we also check whether it still passes the original tests and whether the new forecast promises any extra comfortable hours over staying at home.

Repeat the checks at eight and eleven hours after initialization. These are sensitivity checks on the same forecasts. An additional exploratory schedule opens the atlas once at 16 UTC each day, 8 or 9 AM locally. It uses the latest available 00 UTC run under the ten-hour assumption. It starts with an identical plan and sees three later runs. A short-lived change between morning visits may go unseen. The schedules describe hypothetical use. They cannot establish the actual historical publication time or when anyone would have opened the atlas.

### What counts as evidence?

Each camp-week is a scenario. Neighbors can share forecasts, destinations and regional weather. We report the number of distinct planned forecast cells each week and count a cell only once within that week if several plans trigger review there. The eight travel windows do not overlap. The weather can still be related across weeks. We use descriptive counts with no independent-trial assumptions, significance tests or extrapolation to winter.

The review threshold and the 80-point cutoff express preferences. Neither an alert nor a later forecast establishes what actually happened. A comparison against measured wind and independent camping outcomes is needed to assess whether alerts helped, whether changes were missed and whether packing up paid off.

## Reproduce the replay

Read [the weekly counts](summary/stability.csv) or try the [Python exercise](learning.md#6-how-often-does-a-new-forecast-change-the-choice) without private data. The first column gives Monday's initialization date. The switch counts use `compared`. The alert counts use `plans`. The column `both_schedules` counts plans that triggered at least one alert under both the ten-hour and morning-only schedules, even if at different times.

To rerun from the original private snapshot with Python 3.12 and Node.js, use these commands from the project root. They run offline.

```sh
python research/stability.py
python research/stability.py --weekly
python research/stability.py --wind-test
python research/stability.py --alerts
python research/stability.py --detours
python research/stability.py --save
```

The last command writes a private, content-addressed JSON report under `data/experiments/stability-v1`. It includes scenario identifiers, model points, dates, hourly counts, wind examples, detour tests, the first alert, settings, software versions, input hashes and source code hashes. Keep it and the snapshot out of Git. Only the aggregate CSVs are intended for publication.

For the separate catalog comparison, run `python research/stability.py --catalog data/review/campsites-access-20261215.csv` with the private review snapshot. The replay uses the ten-hour schedule, validates all original forecast points and requires every original camp with the same location, precision, type, coast, shoreline tag and forecast permission. Additional camps are outside the comparison. The private report records both catalog hashes. The [Python exercise](learning.md#13-which-trips-can-we-still-compare) uses only the aggregate table.

For a **new private acquisition**, prepare the [private catalog](operations.md) first. Run `python research/stability.py --fetch` only if the provider's [terms](https://open-meteo.com/en/terms) and usage limits permit the workload. The command sends only unique weather points rounded to 0.01° for eligible camping leads marked `forecast_point=rounded`. The study supports one batch of up to 40 points per issue. Rerunning acquisition with the same catalog skips existing validated files. A changed roster or damaged file stops the run. Keep the original snapshot intact. A fresh download can differ from the published experiment.

* Each saved response includes its actual retrieval time, source, request, initialization and response digest. Simulated clocks are passed to the atlas modules in memory. No historical reply enters the operational forecast cache, decision storage or station archive.
* Check the query and response sequence, UTC timestamps, 216 hourly leads, units, geographic alignment, and agreement within each shared grid cell. Require the same grid assignment throughout the study. Wind and gusts arrive in km/h and the atlas converts them to mph.
* Preserve every scheduled issue in the manifest. A missing issue excludes its entire week and produces a nonzero exit. Incomplete snapshots cannot produce the weekly CSV. Invalid files or mismatched comparisons stop the replay.
* The aggregate tables derive from modified ECMWF data via Open-Meteo under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Exact numerical reconstruction requires the original private panel and forecast replies.
