# When does moving still pay off?

**Stage 153 · January 1, 2027 UTC · Retrospective check of the planner**

For a two-day move, one extra comfortable hour falls short. That made the old preview hard to interpret. It said to finish setting up by 2 PM and offered a gain of one to seven hours. The one-hour outcome required arriving too late.

| First free hour at the destination | Stay | Move | Extra hours | Meets the two-hour minimum? |
| --- | ---: | ---: | ---: | --- |
| 9 AM | 1 | 8 | 7 | Yes |
| Noon | 1 | 5 | 4 | Yes |
| 2 PM | 1 | 3 | 2 | Yes |
| 3 PM | 1 | 2 | 1 | No |
| 5 PM | 1 | 2 | 1 | No |

The [planner](operations.md#what-is-left-after-the-drive) now shows **2–7 extra hours by 2 PM** in the preview and original saved comparison. Expand the line to see the full range including late arrivals. Entering 3 PM still changes the recommendation to stay. The cutoff uses the destination clock and includes the hour starting exactly then. The driver still has to check road distance and access.

## How often could that difference matter?

We replayed the [December road study](road_ends.md). Each of 20 received forecasts had 32 eligible starting camps. Nine other scheduled forecasts were unavailable. Each search started tomorrow in local time and included free destinations within 100 km straight-line in either direction. We counted the leading wind proposal before entering road distance. All other move tests applied.

| Days | Proposed moves | Needed a cutoff | At 5 PM, positive but too small | Tie | Better to stay | Cutoff before noon |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 48 | 16 | 8 | 2 | 6 | 5 |
| 5 | 33 | 0 | 0 | 0 | 0 | 0 |
| 7 | 37 | 3 | 2 | 1 | 0 | 1 |

The three 5 PM outcomes partition only the proposals with a cutoff. Among the 16 two-day cases, one offered exactly the same gain at every qualifying time. Those cases came from 11 forecasts, seven distinct start dates and ten directed routes. The three seven-day cases covered three forecasts and dates but just two routes. Repeated trips and overlapping dates limit what these counts can tell us about other weeks. Even the five-day result can change in different weather.

## How we checked it

The [design](setup_range_design.md) came after seeing the example and before counting affected proposals. The [JavaScript replay](check_setup_range.js) compared all nine whole-hour setups against each of 118 proposals, keeping the same camps, dates and forecast. We checked both fresh previews and saved originals. [Python](setup_range.py) separately calculated hourly scores, the wind tests and hours available after travel from the archived data. The preview endpoints agreed with the first and last passing times throughout. Of 1,062 trials, 988 passed and 74 fell short. The trials carry no arrival probabilities.

Every whole hour from 9 AM through 4 PM counts if its unrounded score reaches 80. Staying retains all qualifying hours. Driving removes destination hours before setup on the travel date only. Each one-hour delay can forfeit at most one hour. That explains why the last passing time always meets the minimum exactly and one hour later falls one short. This reasoning applies to the setup test only. It says nothing about actual road conditions or campsite wind.

[Aggregate counts](summary/setup_range.csv) · [Python exercise](learning.md#153-how-late-can-you-set-up)

Run `node --test research/test_setup_range.js` and `python -S -m unittest discover -s research -p test_setup_range.py` for synthetic checks. The original private archive supports `python -S research/setup_range.py --verify`. With the local atlas and Playwright Core, `node research/check_setup_range.js` checks touch and desktop layouts, road entries, the original saved comparison, setup trials and the local day boundary in disposable offline sessions. These checks verify the displayed arithmetic. We have no user study of comprehension or field outcomes.

Forecast input modified from ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
