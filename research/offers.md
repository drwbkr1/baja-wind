# When a free beach search comes up empty

**In 107 of 147 empty searches, neither change produced enough benefit to move.** Eight had a qualifying option only when the local filter was relaxed. This is an exploratory replay of a single forecast. The same seven starting camps recur across 21 overlapping stays.

[How to compare the options](operations.md#when-no-camp-matches) · [Python exercise](learning.md#58-how-many-searches-favored-a-move) · [Counts](summary/offers.csv) · [Comparison plan](offer_design.md)

## What would I see on the road?

With a free beach filter, start a five-day comparison within 100 km. In the saved forecast, seven of 30 starts had no matching beach on a different forecast point. For all seven, the next radius with results was 150 km. At four of them the leading wider option was on the opposite coast. Even a large wind improvement there needs a road check.

The second button keeps the original radius. One start could find another free camp by relaxing the beach filter. The other six had to open the fee filter to find a local match. Both buttons preview the first ranked camp under their own settings. They leave the watch and any saved plan alone.

| Wind and direct-distance tests | First five days | All stay windows |
|---|---:|---:|
| Only the wider free beach search passed | 3 | 23 |
| Only the local change passed | 0 | 8 |
| Both passed | 1 | 9 |
| Neither passed | 3 | 107 |
| Empty initial searches | **7** | **147** |
| All initial searches | 30 | 630 |

The five-day example is part of the right column. The eight local-only cases came from two starting camps. A local option can still be far by road. Even when both pass, the atlas keeps them separate because one could involve a fee or a much longer drive.

## Why timing appeared to make no difference

The same calls passed after subtracting time through noon or 3 PM. We checked the hour losses after seeing these identical totals. Of 49 passing leads across the two options, 44 lost at least one comfortable hour by noon and 44 by 3 PM. The remaining advantage still met the minimum of one extra comfortable hour per day of the stay. The nine cases with both options passing each count twice toward 49. Those 49 leads describe **seven distinct directed trips**. [Other forecasts](departure_study.md) show that setup can change the answer.

## What was checked

We used the [frozen 60-location roster](beach_change.md) and its complete ECMWF IFS run initialized on 15 December 2026 at 12 UTC, retrieved on 16 December at 02:35 UTC. We replayed every consecutive stay of two to seven days within 16–22 December. Every start used the default wind preferences, unrestricted direction and both coasts. The five-day example was inspected before specifying the broader comparison.

The [browser logic](offer_study.js) applied each proposed change, checked the actual first camp against the preview, then tried both setup times. The [independent calculation](offer_study.py) reconstructed the candidates, scores, distance penalties, ranks, move tests and missed hours from the original hourly data. It used the December local offsets for each state. Forecasts derived from [ECMWF IFS via Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

There are no measured trips, field observations or verified overnight permissions in this comparison. It cannot establish that a move would have helped in practice, estimate rates for the season or demonstrate forecast skill. A watch remains an option when there is no comparison.

### Reproduce

From the project root, use Python and Node with the private roster and verified original receipt. The optional [browser check](check_offers.js) exercises the locally built atlas in fresh offline contexts with Playwright Core and Chromium. A later forecast or roster can change the browser counts.

```text
python -S research/offer_study.py --verify
node research/check_offers.js
```

Only grouped results and synthetic tests are public. In the CSV, `wind` uses the direct-distance test before setup. `afternoon` means 3 PM local. `open_fees` counts local offers that needed all fees. `opposite` counts wider offers with a leader across the peninsula. The four paired outcomes exclude any search lacking one of the two offers. The last four columns are follow-up checks on repeated origins, directed trips and lost hours.
