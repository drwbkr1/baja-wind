# What can we check before 9 AM?

At 8 AM on December 19, the updated forecast still favored moving by **eight comfortable hours** with a noon setup. The destination scored about 84 for Daytime and staying scored 64. It looked like a good drive. Two details changed that interpretation.

- The unrounded scores gave a **19.6-point gain** against a **19.9-point requirement**, both displayed to one decimal place. Rounding the two scores first would give a twenty-point gain.
- On December 22 the destination lost **12.8 Daytime points** against staying. The planner tolerates a loss of at most ten points on any date.

The original forecast gave a 13-hour advantage. The new one offered 23 comfortable hours at the destination after noon setup against 15 at the starting camp. Both the gain in hours and the missed checks matter. [Check before leaving](operations.md#morning-daytime-check) now shows them together while all daytime hours are still ahead. The feature leaves the saved plan and its warnings in place.

## What the clock allows

The full planner uses Daytime and General. General needs the night as well as the day. Once the travel date has begun at either camp, some of that night may be missing. A day with every hour from 9 AM through 5 PM still ahead can support the entire **Daytime** calculation.

The check uses the settings from the saved decision. For each local date starting with departure, average the eight daytime scores before removing travel time. Average the dates equally. Check that the current camp averages below 80 and the destination reaches 60. The required gain is 15 points plus 0.05 per kilometre and an additional five for backtracking when applicable. Use the original distance assumption, including the entered road distance if saved. A gain of at least ten points is required on a majority of dates. A loss over ten points on any date also rules out a drive in a full preview.

The hours comparison applies setup separately. An hour counts when its score reaches 80. On the first date, moving loses the destination hours before setup. Trying another setup time can change this total. It leaves the Daytime scores alone. The morning panel cannot check General, determine access, estimate a route or replace the original decision.

## How often could we use this check?

We took the **original moves** from the [five-day replay](stay.md) at the time the computer received each forecast. We kept the same ordered pair and dates and opened each plan once at 8 AM at its origin. Noon setup at the destination was the common example. The [design](daybreak_design.md) specifies the comparison. We reconstructed the latest forecast available by that opening, including the original eligibility and warning checks.

| Saved moves and follow-up | 100 km | 200 km |
|---|---:|---:|
| Original moves | 29 | 45 |
| Morning beyond the archive window | 4 | 5 |
| Latest available forecast already expired | 15 | 23 |
| Usable morning comparison | 10 | 17 |
| Distinct directed routes among comparisons | 5 | 9 |
| Distinct morning forecasts | 4 | 5 |
| Distinct forecast point pairs and windows | 7 | 10 |
| At least five extra hours after noon setup | 10 | 16 |
| Met all Daytime checks | 9 | 14 |
| Met both requirements | 9 | 14 |
| Enough hours but missed a Daytime check | 1 | 2 |

**Coverage was the main constraint.** An issue expires 24 hours after initialization. We excluded mornings beyond the point when the first unarchived issue could have become eligible, even if a previous forecast existed. There were no remaining cases with a current but unchanged forecast, an access or coverage failure, or a major wind warning. An archived computer receipt does not establish that the traveler opened the file in time.

Every eligible update arrived after midnight at one or both camps. At 100 km, five of the ten checks used the very next issue that the earlier study classified as late for a full-day comparison. The other five used a subsequent issue. A morning check therefore asks a different question from repeating the full planner overnight.

**One weather example accounts for all the apparent conflicts.** After seeing the counts we grouped overlapping choices by the ordered pair of forecast points, local clocks, travel date and morning issue. The two conflicts at 200 km shared that combination with the example at 100 km. The wider search also included a trip that lost three hours after setup and failed several Daytime checks. Never add the two radii together.

The comparison uses forecasts on both sides. It cannot tell us which camp was actually more comfortable. The 18 available issues came from 27 scheduled slots, with repeated routes and overlapping dates. No winter observations, personal travel records or field pins entered the analysis. Future work should record when an update actually reached the van and check the wind at both ends before drawing conclusions about decision quality.

## Reproduce

- The [grouped results](summary/daybreak.csv) contain one full row per radius. The `travel_date` and `earlier` rows split **eligible** checks by when the morning issue arrived. `windows` and `conflict_windows` count distinct combinations as defined above. `late_next` counts checks where the original 12-hour follow-up was late. `same_late_issue` counts those using that exact follow-up. `daytime` counts failed distance-adjusted gains. Reasons can overlap. [Python exercise](learning.md#106-when-can-extra-hours-hide-a-poor-drive).
- Run `python -S -m unittest discover -s research -p test_daybreak.py` and `node --test research/test_review.js` from the project root. With the local atlas, Chromium and Playwright Core, run `node research/check_daybreak.js` and `node research/check_departure.js` for offline browser checks.
- With the private archive and roster, `python -S research/daybreak.py --verify` reproduces the counts. Add `--save` for a private report under `data/experiments/daybreak-v1`. The [Python replay](daybreak.py) verifies the earlier choice digest, checks receipt times against both state clocks, and recomputes warnings, noon hours and Daytime results from hourly wind and gusts in km/h converted to mph. The [Node replay](check_daybreak.js) uses the actual planner. The December offsets are specific to these dates.

Modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
