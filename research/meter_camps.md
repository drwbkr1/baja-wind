# Would a portable meter reading line up with a station report?

**Stage 174 · January 1, 2027 UTC · Retrospective feasibility audit**

**The main obstacle is finding a nearby station.** Across five December days and 32 starting camps, only four camps had even one potential time match within 10 km. Expanding the radius to 50 km raised that to 13. Changing the target minute helped at two of those 13 camps. A time match still leaves the wind at the van unknown.

In the [meter guide](operations.md#plan-a-meter-reading), **Auto** follows the nearest saved station. If **Another station** has a different suggested minute, use the optional shortcut to try that minute. Check when to start the average. Log the time you actually read the meter, even if early or late.

[Design](meter_camps_design.md) · [Reference choices](summary/meter_camps_choices.csv) · [Clock comparisons](summary/meter_camps_matches.csv) · [Python exercise](learning.md#174-do-more-matches-mean-more-observations)

## What could a camper plan in advance?

We simulated eight daytime checks per camp on December 15–19, 2026. At five minutes past the hour we used the latest completed station layer available before then. We fixed the station and minute before examining reports later in that hour. There were **1,280 opportunities**. No personal check-ins were used.

We set aside 160 opportunities where the reserved Ensenada station could affect the choice. At 50 km another 420 had no mapped station close enough. In 416 cases the nearest had a location warning. In 148 of those cases the card offered another station passing the coastal checks. That left 284 opportunities with the nearest alone and 432 with the additional option.

| Radius | Qualifying choices with nearest alone | Matched using nearest and Auto | Choices including alternatives | Matched keeping Auto | Matched using chosen network's minute | Camps with a match | Distinct matched station-hours |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 km | 104 | 96 | 140 | 132 | 132 | 4 | 92 |
| 25 km | 264 | 246 | 356 | 318 | 333 | 10 | 167 |
| 50 km | 284 | 265 | 432 | 373 | 403 | 13 | 186 |

In the last four columns we use the extra reference when offered within the radius, otherwise the qualifying nearest. A match requires a unique closest printed minute within five minutes, in the same hour, with a usable speed. We compared the same station and hour across minute choices. We never used the presence of a later measurement to decide where to look.

## When did switching minutes matter?

All six qualifying stations here were SMN sites. The [previous network study](meter_networks.md) found that :40 often lands directly on an SMN report. It also found a different pattern at airports and SEMAR sites. This sample cannot tell us that one minute works everywhere.

At 50 km, 40 of the 148 extra choices had a different preset from the nearest station. In 30 of those cases, :45 was exactly halfway between two reports. Using :40 resolved all 30 ties and lost no matches. The other ten still lacked a report in range. Across all 432 qualifying choices, a fixed :40 matched 403 and a fixed :45 matched none, with 403 ties and 29 gaps. All 403 matches at :40 were exact printed minutes and retained the same report under shifts of up to two minutes either way.

**The extra 30 matches did not add independent station observations.** With the same reference choices, both Auto and the chosen network's minute used 186 distinct matched station-hours. Changing the minute raised the number of camps with a possible match from 11 to 13. Counting each camp as an independent observation would overstate the evidence.

## When could we have made the comparison?

Of the 403 matches, only **140** had reached the archive within six hours of the planned reading. For 430 of 432 choices the entire 24-hour follow-up fit before the December 21 cutoff. Of those 430, 357 had a match available within 24 hours. These counts describe the collector and its actual schedule. A missing report at the cutoff does not establish an instrument outage.

This is a timing exercise. A handheld average ending at :40 may cover different seconds, height and shelter from a station's measurement. Even an exact printed minute cannot resolve those differences. Keep the raw device export, clock offset, units, interval, height and exposure separately if available. When comparing two camps, choose a common UTC interval in advance.

## Reproduction

[The script](meter_camps.py) checks 30 collection records, 182 source files and the original roster. It excludes held and disputed identities and never opens the reserved station series. The same JavaScript used by the map checks local clocks, Auto and alternative selection. The printed-minute rules preserve ties, missing speeds and ambiguity. An independent reconstruction using normalized timestamps, spherical cosine distances and a separate minute search reproduced all nine reference counts and 36 comparisons. This reuses earlier December data. No winter outcomes or forecast scores entered the audit.

From a public checkout use `python -S -m unittest discover -s research -p test_meter_camps.py` and `node --test research/test_wind_log.js research/test_station_time.js`. With the original private archive and roster use `python -S research/meter_camps.py --verify`. In the [clock table](summary/meter_camps_matches.csv), `nearest` uses the closest station only, `card` includes the additional option and `extra` isolates those additional cases. The last group is already included in the card totals. Run `node research/check_meter.js --guide` against the installed offline atlas.
