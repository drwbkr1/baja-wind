# What did the forecast say at 9 AM?

**Stage 177 · January 1, 2027 UTC · December travel-day replay**

In [one December example](daybreak.md), moving and setting up at noon offered **eight extra comfortable hours** when we checked at 8 AM. At noon the very same forecast offered **eleven**. Three comfortable hours at the starting camp had passed. The destination still missed the Daytime gain needed for the drive, 19.6 points against 19.9. One of the five days still looked 12.8 points worse there.

Open the [saved drive](operations.md#morning-daytime-check) and expand **9 AM replay** to see that earlier comparison. The atlas keeps the hours you can still use separate. A forecast received too late gets an explanation in place of a replay. The saved decision and warning rules stay the same.

[Study design](daytime_replay_design.md) · [Aggregate counts](summary/daytime_replay.csv) · [Python exercise](learning.md#177-which-forecast-was-available-at-9-am)

## How often could the atlas show the earlier comparison?

| Search radius | Starting camp time | Saved moves | Forecast arrived too late for 9 AM | Replay available | Distinct windows | Daytime fell short | Also had enough hours |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 km | 10:30 AM | 29 | 7 | 12 | 8 | 1 | 1 |
| 100 km | Noon | 29 | 7 | 12 | 8 | 1 | 1 |
| 100 km | 3 PM | 29 | 18 | 1 | 1 | 0 | 0 |
| 200 km | 10:30 AM | 45 | 11 | 20 | 12 | 3 | 2 |
| 200 km | Noon | 45 | 11 | 20 | 12 | 3 | 2 |
| 200 km | 3 PM | 45 | 27 | 4 | 4 | 1 | 0 |

Each row starts with the same hypothetical free moves for that radius. At 100 km, four openings fell beyond the archive and six had an expired forecast at each time. At 200 km, five fell beyond the archive, eight had expired forecasts and one had a wind warning. The remaining openings divide between late arrival and available replay. A late forecast could still support an hours estimate.

**By 3 PM a newer forecast often prevented a replay.** At noon all the Daytime shortfalls in the earlier [8 AM study](daybreak.md) could still be shown on the same forecast. At 3 PM the single case at 100 km had dropped out, and only one of the three at 200 km remained available. We never use an older forecast to fill in a comparison for the active one.

**Just one weather example** accounts for every case with a Daytime shortfall and at least five extra hours still possible. Different origin pins can share a forecast point while the drive distances differ. A distinct window here means one forecast issue, ordered pair of forecast points, state clocks and travel date. The searches overlap, the same plans recur and different forecasts can cover the same weather. These counts measure when the explanation is possible. They cannot tell us how often moving was worthwhile in the field.

## What qualifies for a replay?

1. Start from the [original five-day choices](stay.md). Open each directly at the stated time with the latest complete forecast received by then. Use its original receipt time on the computer. The actual time someone could open the file is unknown.
2. Require a usable update with no wind review. Take the earlier of the two local 9 AM starts on the travel date. The same forecast must have arrived by then, with all eight daytime slots at both camps on each date. A trip across time zones may show 8 AM at one camp and 9 AM at the other.
3. Reconstruct the Daytime test at that moment using the saved settings, dates and distance. Omit a replay that would have required wind review then. General needs a full day. This calculation makes no claim that anyone opened the atlas in the morning.
4. Separately count whole comfortable hours still ahead, starting at the earliest remaining whole setup hour for the destination. The final column requires a gain of at least five hours over staying **and** a missed Daytime check. A later setup can reduce the gain. This calculation assumes no minimum driving time.

In the [fixed-forecast autumn check](home_hours.md), the morning comparison matched at all four later times for all 24 moves without warnings. The seven morning shortfalls remained visible. The four warning cases stayed out of the replay. The autumn study used a different travel duration and assumed receipt time.

## Reproduce the comparison

The [replay script](daytime_replay.py) checks the design, the original choices and the earlier table before calling the application. Python independently checks receipt order, expiry, weather cells, warning thresholds, Daytime scores and remaining hours from archived wind and gusts. It leaves unavailable predawn slots empty. The December clock offsets apply to this study period only. See the [forecast sources and attribution](daybreak.md).

- In a public checkout, run `python -S -m unittest discover -s research -p test_daytime_replay.py` and `node --test research/test_review.js`. The [exercise](learning.md#177-which-forecast-was-available-at-9-am) reads only aggregate counts.
- With the private archives, run `python -S research/daytime_replay.py --verify` and `python -S research/home_hours.py --verify`. The CSV includes unchanged issues (`same`), other exclusions (`unavailable`), earlier shortfalls (`prior_short`) and those retained on the same issue (`same_short`).
- With a local atlas, Chromium and Playwright Core, run `node research/check_daybreak.js` and `node research/check_departure.js` offline.
