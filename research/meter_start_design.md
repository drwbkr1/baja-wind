# What if the meter is still off?

**Stage 175 · January 1, 2027 UTC · Retrospective design**

We already know the [original match totals](meter_camps.md). Before counting transitions, fix the following sensitivity analysis. A delayed reading describes a different hour. It cannot recover the wind during a missed interval.

## Timing rule

Keep the selected target minute (:40 or :45) and the duration (1, 2, 5, 10, 15 or 30 minutes). A full average can still finish in the printed minute if the earliest possible finish is strictly before the next minute begins. Assume immediate start and no clock or display lag. Test the first and last milliseconds of the start minute and the following millisecond. Also check readiness at :05, :15, :25, :30, :31, :35 and :38. Validate the atlas calculation against elapsed-time arithmetic. Work in UTC, displaying both state clocks. Do not shorten the average or backdate a reading.

## Paired comparison

Reproduce [Stage 174](meter_camps_design.md) exactly through the choice at :05. Keep its 50 km card option and all exclusions, receipt checks and match rules. Use the selected station's own minute as the main comparison and nearest Auto as a sensitivity. Hold the chosen station and minute fixed even if a new check arrives. Readiness describes the end of setup after planning, never a new selection using later information.

At each qualifying local hour from 9 AM through 3 PM on December 15–19, compare the original reading opportunity with a fresh start deferred by one hour. Count matches in both hours, earlier only, later only and neither. Count distinct matched station-hours in each schedule and how many are shared. Also report matches received within six hours of each respective target. Tabulate the 4 PM origins separately because 5 PM falls outside the original window. Do not count those deferred readings as misses. Do not require a qualifying choice at the later hour. Each duration and readiness combination uses the same two possible hours for a given mark, so report the transition table once per rule and mark.

Treat each pair as a separate hypothetical plan. Never add the two schedules, overlapping camps or repeated setup scenarios as independent evidence. No personal logs, reserved observation series, winter evaluation outcomes, forecast errors or model changes. Publish only aggregate counts and synthetic examples.
