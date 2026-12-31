# Which minute fits the station near camp?

**Stage 125 · 31 December 2026 · Retrospective timing study**

The [earlier airport study](meter_clock.md) suggested taking a meter
reading at 45 minutes past the hour. That worked again at airports
in December. But it put the reading halfway between two reports for
most hours at the six SMN stations we checked.

The [offline guide](operations.md#plan-a-meter-reading) now suggests
**:40 for SMN and :45 for SEMAR and airports**. It shows which station
it used and lets you pick either minute. These settings aim to find a
unique report within five printed minutes. For an exact minute match
at an airport, :40 worked more often.

![At :40, 683 of 720 SMN hours matched exactly. At :45, 718 SEMAR hours matched exactly and 668 airport hours matched within five minutes.](summary/meter_networks.svg)

[Weekly counts](summary/network_hours.csv) · [Paired comparison](summary/network_switches.csv) ·
[Python exercise](learning.md#125-how-many-matches-would-change)

## What carried over to December?

At airports, **668 of 720** hours had a unique match close to :45,
compared with 655 of 720 in November. The December range was 92 to
119 matches per airport out of 120. All six airports had more
matches at :45 than at :40.

- **SMN.** A pair of reports at 10:40 and 10:50 makes both equally
  close to 10:45. We reject that tie before checking either speed.
  Of 720 hours at :45, 683 tied, 36 had no nearby report and only
  one had a unique match. At :40, 683 matched exactly and 37 were
  outside the window. San Felipe had 96 matches at :40, the lowest
  of the six stations.
- **SEMAR.** The same 718 reports matched at either minute. At :40
  they were five minutes away. At :45 they were exact. The other
  two hours were missing under both rules.
- **Airports via IEM.** Changing from :45 to :40 would lose 140
  matches. But exact matches would rise from 77 to 236. At La Paz
  only 17 of the 119 matches at :45 held for every tap from :43
  through :47. At Tijuana 104 of 118 held.

## How often did the time choice matter?

Each row below uses the same 2,160 station hours. The network
schedule uses :40 at the six SMN stations and :45 elsewhere.

| Schedule | Unique within five minutes | Exact | Within four minutes | Stable to two minutes either way |
|---|---:|---:|---:|---:|
| All at :45 | 1,387 | 795 | 1,123 | 1,079 |
| All at :40 | 1,929 | 919 | 1,134 | 1,056 |
| By network | **2,069** | **1,478** | **1,806** | **1,762** |

The network schedule reached 695, 698 and 676 matches in the three
weeks, out of 720 each. Compared to :45 everywhere it added 683
opportunities and lost one. Compared to :40 everywhere the 140 extra
matches were all at airports. These are repeated station hours with
equal weight for the three networks. They cannot estimate how often
a camper will encounter a match on a particular route.

**Exact** means the printed minutes agree. **Within four** keeps an
extra minute for the unknown seconds of two timestamps. **Stable**
requires that the very same report would be selected at the planned
minute and at all four whole-minute shifts up to two minutes either
way. These checks do not establish a shared sampling interval. A weather
station can be far inland, on an island or across a ridge. No field
measurements or forecast errors entered the time choice.

## What the atlas uses

The reference comes from the nearest station in the saved station
layer. At the December 31 build, 46 of 62 listed camps had SMN
references, 12 had SEMAR references and four had airport references.
Those counts can change after a collection. The private roster played
no part in the timing comparison.

The six SMN stations were the existing core panel. Other SMN stations
in the atlas inherit the network suggestion without a station-specific
test. The guide labels old reports, keeps a stable reference while
offline and offers the airport example if a reference is unavailable.
No station data are downloaded when you open it. A new time selection
changes only the example. Save the actual meter time and averaging
period, including early, late and unpaired readings.

## Study record

The [design](meter_networks_design.md) fixed the schedules before
the comparison. We already knew the November results and current
reporting statuses. We used December 1–5, 8–12 and 15–19, 2026, Tuesday
through Saturday, with one opportunity during each local hour starting
at 9 AM through 4 PM. The last northern hour starts at midnight UTC on
the next date. Each of 18 stations contributes 120 hours. These are
later dates at established stations. The study does not measure
performance on new sites.

Only the 91 archived observation downloads from December 14–20 were
used. The first requests reached back before collection began. A
report in the archive may have arrived long after the weather occurred.
The receipt cutoff was **before December 21 at 00 UTC**, preceding the
[winter benchmark](protocol.md). Gaps may reflect the archive window,
reporting delays or measurement availability.

The [driver](meter_networks.py) verifies the catalog, holds, receipt
list, request metadata, payload hashes, station identity and local
clocks. It uses the latest copy of each observation timestamp in that
window. An initially future timestamp, conflicting versions at the same
receipt or distinct timestamps within a minute make that minute ambiguous.
A missing nearest speed stays missing. Zero is a valid speed. There
were no ambiguous or missing-speed selections after the tie checks.
A separate parser and minute-by-minute search reproduced all 4,320
station hour and mark combinations.

The public tables, tests and figure need only the Python standard
library. Run from the repository root.

```powershell
python -S -m unittest discover -s research -p test_meter_networks.py
python -S research/meter_networks_chart.py --verify
```

With the original private archive and Node, run
`python -S research/meter_networks.py --verify`. Adding `--save` keeps
the selected report minutes, receipt references, software versions
and code digests in a private replay. The raw reports, private
positions and individual check-ins stay local.

Routine airport reports came from the
[Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/request/download.phtml?network=MX__ASOS).
Mexican station reports and metadata came through
[SMN, CONAGUA and SEMAR](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php).
The analysis groups timing and availability only.
