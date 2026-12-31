# How long do station reports stay recent offline?

A new forecast and a recent station check can sit beside an old wind report. At 23:46 UTC on December 31, the atlas showed a station check less than six hours old. The nearest station for every one of the 62 camp pins had last reported at least 24 hours earlier. The [trip comparison](operations.md#station-distances-for-a-move) now counts from each observation.

## Six hours with the same layer

Imagine opening a copy at 19 UTC, around midday in Baja, and keeping it open through the afternoon. For each date from December 15–31, 2026, take the last completed station check that day by 19 UTC. Keep that layer fixed, even if an update might later arrive. Twelve dates had a check. December 17 and 23–26 had none by the cutoff and stay blank in the [daily table](summary/station_age.csv).

| Hours offline | Pins with archived reports out of 744 pin-days | Distinct references archived out of 220 station-days | Dates with at least half the pins affected out of 12 |
| ---: | ---: | ---: | ---: |
| 0 | 8 | 4 | 0 |
| 2 | 11 | 7 | 0 |
| 4 | 154 | 43 | 3 |
| 6 | 344 | 100 | 6 |

On December 31 only one pin had an archived reference at opening. Four hours later 14 of the 19 stations used by those pins were past the threshold, affecting 50 pins. On December 22 and 29 all used reports stayed under 24 hours for the entire example. The six-hour column projects the age of the same reports to 01 UTC the following day. It uses no future downloads.

These are repeated references. Several camps can share one station and the same station appears across dates. Counting pins describes the map. Counting stations describes the underlying reports. Neither measures how well the instruments represent a campsite or how accurately the model predicts wind. The selected hour, dates and 24-hour label are operational choices. This small retrospective example cannot estimate how often travelers will encounter old reports.

## Reproduce the counts

Run `python -S research/station_age.py --verify` with the original private archive and frozen December campsite roster. Without `--verify` it prints only the aggregate CSV. The [Python exercise](learning.md#141-when-does-a-report-become-archived) uses that public table alone.

- The [replay](station_age.py) checks the station roster, location holds and dated run metadata. A completed collection can include a failed forecast request. Only stations marked recent at that check enter the [station layer](station_context.py). The report time comes from the latest usable speed after resolving revisions received by then. The report, download and check must be in chronological order.
- Use the 62 fixed pins from the December 31 roster in the [weekly protocol](weekly_protocol.md) across all dates. This reconstructs possible layers for today's roster. It makes no assumption about what a device actually loaded. Assign each pin to the nearest eligible station by great-circle distance with station key breaking ties. Keep the assignment fixed if its report ages out.
- At each offset mark a reference archived when the display clock reaches report time plus 24 hours. Count both the distinct referenced stations and all their assigned pins. `layer_stations` includes stations with no assigned pin. The map menu counts that wider set.
- As a cross-check, a separate query ranked revisions by receipt time, used spherical cosines for the distances and passed the timestamps through the [browser clock](station_time.js). All 48 comparisons agreed on both counts. The December 31 assignments and timestamps also matched the installed file.

No field logs, saved trips or future study outcomes enter this check. It changes no forecast, download schedule, score or relocation rule.
