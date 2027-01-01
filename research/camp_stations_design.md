# Does another station help near a camp?

**Stage 173 · January 1, 2027 UTC · Retrospective coverage design**

The [previous route study](station_pairs.md) considered 13 drives. The [location review](rosalia.md) then removed one disputed position from the map. Looking through the installed atlas showed a nearest station nearly 119 km away and a 19-hour-old report. We want to know when the nearest reference is far away, old or in a different setting and whether looking at another station could help. This is an availability audit. No forecast errors, speeds as outcomes, private plans or winter results enter it.

## Fix the sample and the clock

Use the [frozen roster](weekly.md) of 62 camp pins and the subset of 32 possible starting camps, counted separately. Use the same first collection per UTC date and receipt cutoff as [the timing audit](station_pairs_design.md), December 16 through January 1 inclusive. Retain missing dates as missing. Apply the current exclusions retrospectively. Exclude identity holds and STA_ROSALIA_SEM. Reconstruct the latest usable report known at each check from the verified availability history. Require the collector's recent status. Verify agreement with the map reader using the same cutoff. Keep this layer fixed and age its reports by 0, 6 and 18 hours. These are elapsed times since a check, not times of day. Never insert a later download.

## Comparisons

Use great-circle distances in km from the pin, before rounding. Break ties by station ID as the builder does. Use the existing 10, 25 and 50 km distance screens and report both under 24 hours and at most six hours by report time. Neither threshold establishes representative beach wind.

- Count the nearest station's siting flags from the [coastal screen](short_pairs.md) separately, allowing overlap. Count reports that have reached 24 hours by each display time. A station that ages out remains the nearest in that open file.
- At each radius count pins with a mapped station, with a nearest report under 24 hours, with a nearest report at most six hours old, and with that nearest station also passing the geography screen. Count the same geography and time intersection when allowed to look beyond the nearest. The difference measures added coverage. Split additions into those from the same geographic group and those requiring another group, giving precedence to a passing alternative in the same group.
- Count pins with at least two qualifying stations, at least two geographic groups and a pair from different groups whose latest reports are within 300 seconds. Use the earlier transitive grouping across *all* retained stations, joining those within 10 km or sharing a model point, even if a linking station is absent that day. Separate groups cannot prove statistical independence.
- Count distinct pins with qualifying evidence on any, at least half and all observed dates, for nearest, any, added and time-matched separate groups. Pool pin-check counts separately. Do not treat repeated days, overlapping subsets, radii or shared instruments as independent samples.

No change to which station the map assigns, meter timing, scores or relocation rules. Keep the atlas useful offline. Do not infer that an unflagged station describes conditions at a particular camp. Publish only counts. Keep the roster and per-pin assignments private.
