# Would a busy file cost us a morning wind check?

**December 31, 2026 · Operational replay**

The [atlas builder](operations.md#when-the-atlas-file-is-busy) can now wait through a brief file lock. It can sleep for up to 2.5 seconds for each of two files. Adding **five seconds** to every successful build report in the December replay preserved every morning comparison. That allowance covers the programmed pauses. Reading, writing and transferring a file can take longer.

The closest call was a southern departure at 10:30 AM. The computer reported success at 10:29:31.593 AM local time, leaving **28.407 seconds**. Add 30 seconds and one update misses the cutoff. That one forecast supported four free-camp comparisons and five comparisons at any fee. The two searches overlap.

| Opening and fee setting | Proposed moves | Updates checked at recorded times | With 5 s added | With 30 s added |
| --- | ---: | ---: | ---: | ---: |
| 8 AM · free | 9 | 5 | 5 | 5 |
| 8 AM · all | 15 | 9 | 9 | 9 |
| 10:30 AM · free | 9 | 9 | 9 | 5 |
| 10:30 AM · all | 15 | 15 | 15 | 10 |

[Download the grouped counts](summary/build_waits.csv) · [Try the Python exercise](learning.md#121-was-the-update-in-time)

## What would be missing?

Every comparison lost at 30 seconds had a **smaller** forecast advantage for moving after the update. The older forecasts had expired by then. A saved plan can still tell you what you intended to do, but its previous advantage needs a fresh check.

In a follow-up prompted by the declines, the largest reduction was five comfortable hours in each search. No affected move dropped below the five-hour minimum. One all-fee comparison landed exactly on five. This calculation holds the time left in the trip constant and uses the original noon setup assumption. It says nothing about road access, actual travel time or observed conditions.

The four free-camp checks already unavailable at 8 AM lacked a newer usable issue by receipt time. Making the local write faster could not recover those hours. The all-fee search had six such cases. With added delays of five minutes and one hour, the counts matched the 30-second column. No evening decision in this sample lost its starting forecast.

## Why the date and device matter

We used the [original December reports](atlas_history.md) and [morning decisions](morning.md). This exploratory [plan](build_waits_design.md) was written after seeing the narrow timing margin. We replayed 11 evenings, 32 origins, both fee settings and two next-morning openings. At 8 PM local time the planner considered five days with up to 100 km of direct distance. Nine of 25 scheduled forecast files were missing. We made no replacement downloads.

For each extra delay we kept the original forecast issue times, forecast receipt times and destinations. We checked the evening report first. We then required a newer usable forecast at the morning opening, followed by a successful build report by the same cutoff. Equality counts. At 28.407 seconds all 10:30 AM comparisons still qualified. One millisecond more cost the same checks as 30 seconds.

A completion report gives an upper bound on when the computer wrote a usable file. Shifting that timestamp is a sensitivity test. It cannot tell us when the traveler opened a copy. Repeated comparisons at multiple origins share weather. The result depends heavily on the December 22 forecast. Preserve the original times and measure delays on later runs before estimating how often a delay affects a real trip.

## Reproduce the comparison

The public tests exercise the boundary, a late evening, expiration of an older issue and all 28 published rows.

```sh
python -m unittest discover -s research -p test_build_waits.py
python -m unittest discover -s research -p "test_atlas*.py"
```

The full [replay](build_waits.py) needs Node, the private roster, 16 original forecast issues and the archived build reports. It verifies the two earlier tables, recomputes the move checks and compares the grouped results. An independent calculation using integer milliseconds and the underlying comfort counts matched all 28 rows.

```sh
python research/build_waits.py --verify
python research/build_waits.py --verify --losses
```

In each row, `lost_evening`, `no_update`, `delayed`, `warning` and `checked` partition the proposals. The four `hidden_` counts describe the change in the advantage of moving for delayed comparisons. `older_usable` counts how many delayed cases still had a valid older report. Routes and issues describe checked comparisons only. Keep the fee searches and opening times separate.

Modified ECMWF IFS via the [Open-Meteo Single Runs API](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We computed comfort hours and simulated delayed access to the archived forecasts. The reports, individual trips and locations stay private.
