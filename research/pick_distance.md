# Is the first wind pick worth the drive?

With a current camp on the northern Gulf, the five-day preview found no comparable free camp nearby. The three numbered cards showed places over 950 km away. Both results fit their settings. The map covered Baja and the planner checked only free camps within 100 km.

Set your current camp and tap [Near my camp](operations.md#searching-near-a-camp) beside **Top wind picks**. Look for **Current camp** on the cards. Staying can win on wind alone. Use the trip panel above them for the comparison that accounts for moving.

![In 512 all-fee searches the first card was over 100 km away 436 times. With the radius applied, 232 leaders were paid alternatives, 130 were home, one shared its forecast, 127 fell short and 22 were recommended drives.](summary/pick_distance.svg)

## What the radius changes

The three rows below replay the same 512 decisions with different fee settings. The first two counts use the broad map. The rest use a 100 km radius centered on the current camp.

| Fee filter | First beyond 100 km | All three beyond | No local pick | Home first | Other camp first | Local leader matches a move |
|---|---:|---:|---:|---:|---:|---:|
| All fees | 436 | 342 | 0 | 130 | 382 | 22 |
| Free camps | 426 | 337 | 96 | 96 | 320 | 25 |
| Free beaches | 426 | 337 | 96 | 96 | 320 | 25 |

In the all-fees search, every one of the 32 starting camps saw all three cards beyond 100 km at least once. At ten starting camps that happened on every available issue. These are follow-up counts of origins after the main comparison.

**Why so few moves?** With all fees visible, the preview still checks free alternatives. Of 382 other camps in first place locally, 232 charged a fee. One shared the current forecast point. Of the remaining 149, 127 fell short on the planner's [wind and travel checks](operations.md#stable-relocation-plans). That left 22 recommendations for the first card. All 22 also passed the noon setup test. The preview recommended another free destination three more times when the card showed a paid camp. Those 25 moves covered eight distinct one-way trips.

A paid current camp can win first place and still have a free alternative to compare. A free beach search can show a card yet have no separate forecast to test. In the free beach row, 144 previews had no comparison, 343 favored staying and 25 favored checking a drive. Of the 144 without a comparison, 96 had no matching card at all.

## Could first place cost time outside?

For each away leader we counted daytime hours scoring at least 80 over the next five full local dates. We compared with staying, even if the current camp was outside the fee filter. For noon setup we removed all qualifying hours before noon on the first day away. Staying keeps the morning.

| Fee filter | Away leaders | Fewer hours than staying | Fewer after noon setup |
|---|---:|---:|---:|
| All fees | 382 | 19 | 74 |
| Free camps | 320 | 82 | 149 |
| Free beaches | 320 | 78 | 148 |

The first card ranks **average** Daytime comfort. A place with a better average can have fewer hours over the cutoff. The two free searches can also exclude a calmer paid home. The counts describe different pools of alternatives. They do not show a causal effect of fees or of the shortcut.

## How to check the comparison

- The [design](pick_distance_design.md) preceded counting. We reused the [December sample](repeat_design.md), with 16 complete issues of 25 scheduled from December 17 at 12 UTC through December 29 at 12 UTC. Nine missing issues contribute no choices. At each recorded receipt both states agreed on the first local date. We used the original roster, 32 eligible origins, the default scores and either direction. The unrestricted search still honors the selected fee filter. The default free preview and the free beach preview use their own eligibility rules.
- Read the [table](summary/pick_distance.csv) by filter. Use the three summary rows or the individual issues. Within a row, `empty`, `home`, `fee`, `shared`, `short` and `qualifies` partition the local leaders in that order. `named` counts qualifying leaders that were also the recommended destination. `drives` counts distinct origin and destination pairs across all moves in that row. Adding issue counts would count repeated drives several times. [Try the exercise](learning.md#102-how-many-first-picks-are-within-reach).
- Run `python -S -m unittest discover -s research -p test_pick_distance.py` for synthetic tests. With the original local archive and Node, run `python -S research/pick_distance.py --verify`. Add `--csv` to print all rows or `--save` for a private record in `data/experiments/pick-distance-v1`. The [Python replay](pick_distance.py) checks the [application](check_pick_distance.js) on all 1,536 searches, including the other two cards, shared points, trip choices and hours after setup. A separate reading of the original responses reproduced the cards, distances relative to 100 km and hour differences.
- Forecasts overlap in place and time. The dates, straight-line distances and assumed setup do not establish road access, actual arrival, observed comfort or whether people make better decisions with the shortcut. No winter observations or personal journeys enter the comparison.

Modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The roster, individual forecasts and trip records remain private.
