# Can we observe both ends of a move?

Across **84 wind choices on 15 distinct directed trips**, none had a usable reference at both ends within 10 km and on the respective forecast points. A nearby station in the atlas can help describe the setting. Its readings cannot establish whether relocating made the day calmer.

## What counted

The [design](observation_design.md) fixes the distance, clock, coverage rules and placement priorities. We joined the 23-camp [road replay](road_choices.md) at 100 km to the seven reference or candidate instruments from the [autumn station screen](station_screen.md). A choice is one qualifying destination from one starting camp on one issue date. Multiple destinations can qualify together. Each directed trip counts once regardless of repetitions. Eight Monday issues form the selection sample. Tuesday through Thursday overlap those weather events and reuse sites.

We checked positions against the common December 14 12 UTC grid and verified the camp points against the 64 autumn issues. The comparison uses availability flags for 16–23 UTC on each of three following dates. A possible pair requires six simultaneous hours each day, separate station groups, different forecast points and separation over 10 km. The fixed UTC clock can differ from local daytime. No measured wind outcomes were scored.

| Existing observations | Both endpoints covered on Mondays | Qualifying pair on Mondays | Both endpoints covered Tue–Thu | Qualifying pair Tue–Thu |
|---|---:|---:|---:|---:|
| 10 km and matching point | 0/22 | 0/22 | 0/62 | 0/62 |
| 10 km alone | 3/22 | 0/22 | 4/62 | 0/62 |
| 25 km alone | 6/22 | 3/22 | 8/62 | 4/62 |

Keeping the point requirement at 5 or 25 km still produced zero pairs. At 10 km alone a single station near both camps cannot measure their difference. All seven qualifying occurrences at 25 km alone represented the same directed trip. Greater distance also increases the risk of measuring a different exposure.

## What extra measurements could tell us

The [coverage table](summary/observation_gaps.csv) reports all scenarios. We tried all 2,048 sets of up to three locations from the frozen 23. Each hypothetical monitor supplies all 24 hours at its own pin. The Monday objective prioritizes distinct trips, weeks, choices and fewer additions, then uses stable private identifiers.

- One additional instrument covers no pair. Two can cover one trip on four Mondays.
- Two different sets of three tie at two trips and seven choices across five Mondays. The selected set uses three approximate area pins. Only one of the tied sets could compare two different destinations against the same origin on the same date.
- In a separate [travel sensitivity check](summary/observation_travel.csv), we reused the [drive study](drive_study.md) assumption of an extra 50 km and noon setup. Four or five Monday choices still passed depending on the tied set. Only one opening retained two destinations, for the first set. No remaining choice had a connected distance under the road screen excluding tracks.

Before collecting new measurements, verify the actual overnight spaces, instrument siting and approaches for a common starting camp and two alternatives. A single traveling instrument could document conditions at the visited site. It cannot recover simultaneous conditions at a camp left behind. These best-case counts do not demonstrate access, representative wind, prediction skill or a benefit from moving. The winter evaluation stays separate.

## Reproduction

From the project root with the frozen private inputs present, run `python -S research/observation_gaps.py --verify`. It compares 16 coverage rows and six travel rows with the public files. Use `--save` only for a private placement report. The [Python exercise](learning.md#41-can-we-observe-both-ends-of-a-drive) uses the public tables alone.
