# How close is a useful wind report?

**Stage 173 · January 1, 2027 UTC · Retrospective availability audit**

At just **seven of 62 camps** did we ever find a station within 10 km that passed the coastal location checks and had a report at most six hours old. Four camps had one on every observed date. A traveler can see a recent report from a nearby station and still be on the other side of a headland.

Open **See more → Wind**. The [station card](operations.md#station-distances-for-a-move) shows distance and report age even when closed. Look for a short warning such as **Inland station** or **Far from camp**. The expanded card gives the reason. **Another station** offers an additional map reference when it fills a gap. The nearest station still sets the optional meter timing.

[Design](camp_stations_design.md) · [Nearest station](summary/camp_stations_nearest.csv) · [Coverage](summary/camp_stations_coverage.csv) · [Distinct camps](summary/camp_stations_pins.csv) · [Python lesson](learning.md#173-how-many-camps-gained-a-wind-reference)

## How often did another station help?

We looked at the first collection check on each UTC date from December 16, 2026 through January 1, 2027. Fourteen dates had a check. December 23–25 had none. One day lacked the airport batch at the first check. We kept that gap. Each of the 62 fixed pins appears 14 times, giving 868 camp checks.

The table starts with the stations on the map at collection. It then checks the observation time, applies the [coastal location screen](short_pairs.md) and looks beyond the closest station. The six-hour cutoff uses the original wind report time. The map's collection timestamp can be much later.

| Radius from pin | Nearest in range | Also at most 6 h old | Also passed location checks | Any station passing both | Additional cases | Two qualifying IDs | Two qualifying groups |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 km | 112 | 110 | 79 | 92 | 13 | 8 | 0 |
| 25 km | 320 | 288 | 207 | 245 | 38 | 36 | 0 |
| 50 km | 545 | 502 | 289 | 353 | 64 | 90 | 14 |

**Sixty-four added cases came from ten camps.** Five of the ten gained coverage on at least seven dates. The nearest station passed at least once at 22 camps and searching all stations raised this to 27. Some camps only needed a substitute on particular dates. Even at 50 km, 35 camps never had a qualifying reference.

Every addition at 50 km had an option in the nearest station's geographic group. Two IDs passed together on 90 checks. Only 14 included separate groups and **none** had a pair from separate groups whose latest reports were within five minutes. Two stations in the same area can have different shelter, and separate areas can share weather. A second marker alone offers little evidence for an independent comparison.

The 32 possible starting camps are a subset. At 50 km the corresponding six-hour counts were 133 camp checks with the nearest station and 194 with any station out of 448. Seven starting camps benefited at least once. Do not add these counts to the full sample.

## What went wrong with the nearest reference?

- **Distance.** On 323 of 868 checks the nearest mapped station was over 50 km away. Distances start at the pin. An approximate camping area may differ from the overnight spot.
- **Setting.** The nearest station had at least one warning on 406 checks at any distance. It was over 10 km inland on 193, mapped on water on 65 and on an island on one. The counts also include 97 near the waterline, 211 outside the elevation range and 175 with a terrain discrepancy. Flags overlap.
- **Age.** At the check, 817 nearest reports were at most six hours old. After six more hours offline none met that cutoff. After 18 hours, 51 nearest reports had reached 24 hours. At that point 353 cases still had a coastal reference under 24 hours within 50 km. These older reports cannot describe a sudden change since the last measurement.

## How often would a camper see the extra station?

The atlas looks first for an additional station passing the six-hour and geography checks. If none qualifies and the nearest has a location warning or has reached 24 hours, it can show an unflagged alternative under 24 hours old. These are browsing choices. They have no role in scoring or recommending a move.

In a [follow-up replay of the card](summary/camp_stations_cards.csv), 59 cases gained coverage under both age limits, five under the six-hour limit alone and five under the 24-hour limit alone. That gives **69 of 868 checks** with the extra option at collection time. Leaving the same atlas open for 18 hours reduced that to 64. All 64 alternatives at that point were over six hours old. The two stations can be close together, and neither can establish current wind at the van.

## Reproduce and interpret

[The script](camp_stations.py) uses the verified [December roster](weekly.md), [collection history](station_pairs.md) and [geography metadata](station_screen.md). It excludes held identities and the [disputed maritime position](rosalia.md) throughout. Groups connect stations within 10 km or sharing a model point, including chains across the remaining catalog. The script checks source receipts, availability and report times against the map reader. A separate calculation used SQL maxima at each cutoff, spherical cosine distances and connected sets to reproduce the counts for both samples at every radius and elapsed time.

Use `python -S -m unittest discover -s research -p test_camp_stations.py` and `node --test research/test_station_time.js` with the public checkout. With the original private inputs use `python -S research/camp_stations.py --verify` and `node research/check_camp_stations.js`. The browser check exercises the installed file offline. The replay holds each layer fixed, even when a later download existed. It cannot tell us which days a traveler actually opened a file.

This measures availability. The repeated observations are clustered by location, date and shared stations. No report establishes the wind at camp or demonstrates better forecast accuracy. A useful next check is whether an actual meter observation could be paired with archived station reports at the same time. Keep those matches separate from choosing a second point on a map.
