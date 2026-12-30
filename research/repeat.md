# Did the same drive still qualify one forecast later?

**Requiring two forecasts to agree would have filtered out two moves that soon fell short and two that still qualified.** That trade-off comes from eight comparable five-day moves on four drives in December. The atlas shows the earlier forecast as context when you review a move. It keeps the existing decision and warning rules.

[Read the preview](operations.md#did-the-previous-forecast-agree) · [Count the trade-off in Python](learning.md#64-what-would-we-miss-by-waiting-for-agreement) · [Grouped counts by issue](summary/repeat.csv)

## Following one decision through three forecasts

Imagine opening the atlas on a Tuesday and seeing a move for Wednesday through Sunday. Could you have made a case for that same drive using the previous forecast? Would the next forecast keep it above the cutoff? A fresh search on Wednesday would start on Thursday and could suggest a different beach. Instead we kept the two camps, the exact local dates and the travel assumptions fixed.

We selected each move using only the middle forecast. We checked the same drive against the preceding and following runs, each initialized 12 hours from the middle one. The neighboring forecasts only had to meet the [move tests](operations.md#what-justifies-a-move) for this drive. Another destination could rank higher. An update had to arrive before local midnight starting the first travel date at **both** camps. We required the same forecast points and matching UTC hours.

### Default five-day search

Across 320 searches for free camps starting tomorrow there were 80 watches without a comparable alternative, 224 stays and 16 moves. Eight moves had a follow-up before the travel date. The rest arrived too late for this question. We excluded them from both columns of outcomes.

| Did the preceding forecast support the move? | Still qualified next run | Fell short next run |
| --- | ---: | ---: |
| Yes | 4 | 0 |
| No | 2 | 2 |

A rule requiring previous agreement would have kept four of the six moves that still qualified. Only three middle issues contributed comparable moves, all initialized at 00 UTC. Three of the four repeat passes came from the same issue. The eight moves span four directed drives. The groups can share roads, camps and weather. This is too little evidence to make agreement a requirement.

### What changes with more lead time or paid beaches?

Each row covers 32 starts on ten middle issues. **Repeat** means the preceding forecast also supported the drive. **New** means it fell short in that earlier forecast. Each fraction counts how often the next run still supported the same drive among comparable moves in that group.

| Search | First travel day | Moves | Late follow-up | Comparable drives | Repeat | New |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Free camps | Tomorrow | 16 | 8 | 4 | 4/4 | 2/4 |
| Free camps | Day after tomorrow | 24 | 0 | 6 | 15/17 | 4/7 |
| Beaches, all fees | Tomorrow | 24 | 12 | 6 | 5/7 | 3/5 |
| Beaches, all fees | Day after tomorrow | 39 | 0 | 13 | 21/26 | 8/13 |

Starting a day later leaves time for the next issue but changes which five days are compared. On the delayed beach search even five repeat picks fell short at the next update. Requiring prior agreement would have dropped eight newly qualifying moves that persisted. The rows overlap and should be read separately.

All three forecasts came from the same model. Persistence describes how that model and the decision rules behaved. We did not measure wind at the camps, road access, actual trips or traveler comfort. The exercise gives no probability that a particular drive will be worthwhile.

## Archive and reproducibility

The [exploratory plan](repeat_design.md) records the earlier work and live search seen before this replay. The private campsite cache held 16 of 25 expected 00 and 12 UTC issues between December 17 at 12 UTC and December 29 at 12 UTC, 2026. Of 23 possible middle issues, ten had both immediate neighbors. Gaps remained gaps. These counts apply to the campsite cache only. We used no station observations, saved user decisions or winter evaluation outcomes.

The fixed roster had 62 entries after the [beach expansion](gulf.md). Each middle issue used its actual receipt time, the usual comfort settings, either direction, a 100 km direct search and no setup losses. Five full local dates began one or two days after the local date of receipt at the starting camp. The [planner replay](repeat_study.js) selected the leading eligible drive. The [Python check](repeat_study.py) separately reconstructed local dates, scores, search membership, ranking and both follow-ups from hourly data. The fixed UTC offsets apply only to these winter dates.

Run `python research/repeat_study.py --verify` with the matching private roster and original archive. The script checks the plan and file digests, request locations, forecast timestamps, units and receipts. Use `--save` to preserve a private case record. The public CSV includes one total row (`middle_utc=all`) per search and start day. Count distinct drives from the total row. Summing issue-level drive counts would count repeat drives more than once. `unavailable` includes `next_late`. No other comparison was missing among the selected moves.
