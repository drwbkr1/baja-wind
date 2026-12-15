# Can we compare coastal wind using airport reports?

**December 15, 2026 UTC · Autumn availability study.** Loreto airport could give Santa Rosalía its first comparison within 200 km in this screen. We found reports within five minutes of each other in **410 of 448** daytime slots. The pair passed our minimum coverage rule in **15 of 16** three-day windows. Only **three** had every reading.

![La Paz airport and Todos Santos had 15 qualifying windows and 14 complete ones. Dropping halfway reports reduced complete windows to six. Loreto airport and Santa Rosalía fell from 15 qualifying and three complete to 11 qualifying and none complete.](summary/airport_matches.svg)

[Try the Python exercise](learning.md#21-how-much-wind-data-can-a-passing-window-lack) · [Compare the two matching rules](summary/airport_matches.csv)

This is a lead for a future wind comparison. The result depends on how we match the clocks. Neither airport adds a geographic group beyond those already explored. The [winter study](protocol.md) and the atlas are unchanged. No wind differences or forecast errors were scored here.

## Why the clock matters

Suppose an airport reports at 15:43 UTC. It misses a 16:00 target with a 15-minute tolerance. Widen that tolerance to 20 minutes and the airport qualifies, but its observation could be 17 minutes earlier than the other station’s. Pair the airport report with the scheduled **15:40** station reading instead and the gap is only three minutes. If that reading is missing, the pair loses that hour.

We checked three approaches in sequence. All reuse the same eight weeks, October 5 through November 29, 2026. Each date contributes eight targets. To pass, a window needs at least six paired readings **on each of three days**. Monday through Wednesday and Thursday through Saturday give 16 windows. Sundays count only in the hourly and daily totals. We call a pair recurring when it passes at least 12 windows and both stations qualify individually.

| Clock rule | La Paz airport and Todos Santos, hours / windows | Loreto airport and Santa Rosalía, hours / windows |
|---|---:|---:|
| Whole hour, airport within 15 min | 48 / 0 | 90 / 0 |
| Whole hour, airport within 20 min | 430 / 15 | 411 / 15 |
| 15:40–22:40 UTC, airport within 5 min | 402 / 15 | 360 / 6 |
| 16:40–23:40 UTC, airport within 5 min | 395 / 14 | 360 / 8 |
| Nearest ten-minute mark, earlier on ties | 430 / 15 | 410 / 15 |
| Nearest ten-minute mark, drop ties | 409 / 15 | 368 / 11 |

1. **[Original design](airport_design.md).** Use the 16–23 UTC targets from the [coastal screen](station_screen.md). Choose the closest routine airport report by time before inspecting wind. The planned 15-minute rule yielded **no qualifying airports**. At 20 minutes the median report was 20 minutes early in La Paz and 17 minutes early in Loreto. Widening to 29 minutes changed neither pair’s counts.
2. **[Shifted clock](airport_clock.md).** After seeing that pattern, we tried moving the fixed clock. Both stations now report within five minutes of one another. At Loreto, the same number of matched hours can give different numbers of qualifying windows. The distribution of gaps by date matters.
3. **[Nearest scheduled reading](airport_matching.md).** Keep the airport report selected within 20 minutes of each original target. Choose the nearest scheduled ten-minute mark at its partner. A 15:45 airport report is exactly halfway. Use 15:40 or drop the airport report in the stricter check. Choose the mark before looking at the partner's observations. Each report is used at most once per comparison and rule.

With the earlier mark on ties, **283 of 430** La Paz matches and **112 of 410** Loreto matches were in the same minute. The median gaps were zero and two minutes respectively. Dropping ties removed 43 Loreto airport reports, of which 42 had a partner. That takes Loreto below the recurring threshold. A short time difference cannot establish that the sensors average wind over comparable intervals.

## Do the airports add independent locations?

- **Loreto (MMLT)** lies about 173 km from Santa Rosalía, outside the atlas’s default straight-line radius. It shares a forecast point with two earlier Loreto diagnostics. Their [siting and data issues](feasibility.md) make the airport worth investigating separately. Santa Rosalía passed the historical coverage rule but lacked recent speed readings at the snapshot. Check for sustained reporting before planning a new study.
- **La Paz (MMLP)** lies about 71 km from Todos Santos. The airport falls within 8 km of the La Paz pilot station. The two La Paz instruments belong in the same geographic group. Their comparisons with Todos Santos share the same partner.
- **Mexicali, Tijuana and San José del Cabo** exceed the 10 km coastal limit. **Cabo San Lucas airport** exceeds the 100 m elevation limit. Raising that cap to 175 m still leaves a discrepancy above 25 m with the nearest surface posting. This is a flag for investigation.

With a whole-hour tolerance of 20 minutes, the maximum number of recurring pairs that can be chosen without reusing a group rises from **three to four** within 200 km. Within 100 km it stays at two. No qualifying airport pair adds two previously unstudied groups. Nearby sites or sites sharing a December forecast point stay together, including chains. A December grid check cannot confirm the forecast point returned on a different date. Counting groups also cannot establish independent weather or sensor lineage.

**Next test.** Confirm reporting conventions, exposure, instrument height and averaging periods. Choose the clock and treatment of halfway cases before using new observations. Match forecast valid times to the actual observation window and preserve the forecast receipt cutoff. A model target at 16:00 cannot automatically stand in for a reading at 15:40. The clock adjustments here are exploratory.

## Inspect and reproduce

- [Airport hours](summary/airport_hours.csv) includes all six airports. `reports` counts all routine reports across the 56 dates. `hours` counts matched targets. `minimum` is the smallest number of first-four-week matches for any one clock hour. `median_min` is the signed offset from the selected clock. Negative means early. `prior_group` flags a group used in earlier work.
- [Pair coverage](summary/airport_pairs.csv) gives hours, days and windows, including diagnostics for endpoints that fail the individual screen. [Group totals](summary/airport_totals.csv) count only qualifying pairs in `recurring`. Select one clock shift, tolerance, elevation cap and radius at a time. The original Mexican station list stays fixed. The [ten-minute comparison](summary/airport_matches.csv) reports requested marks and actual matches separately. `complete` requires every one of 24 targets.
- The [driver](airport_screen.py) checks 63 original receipts before December 15 at 01 UTC, including two airport downloads. Only the December 14 airport request spans the study dates. The 6,142 routine reports match the [pilot totals](summary/airports.csv). We use the [Iowa Environmental Mesonet archive](https://mesonet.agron.iastate.edu/request/download.phtml?network=MX__ASOS) in UTC, routine reports only, `sknt` in knots, accepting 0–150 knots before conversion to km/h. IEM describes limited quality control. A missing gust stays unknown. [Station metadata](https://mesonet.agron.iastate.edu/sites/networks.php?format=html&network=MX__ASOS) supply airport locations and elevations.
- Wind availability at the partner stations uses [SMN, CONAGUA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php) reports and the [original revision and coverage checks](station_screen.md#screen-design). We use timestamps to minute precision. Equal-distance airport reports, conflicting duplicate reports and invalid nearest speeds are excluded. The airport screen retains the same 80% coverage, 20-day minimum per clock hour during the first four weeks, flat-series and geographic checks as the original screen. The [geographic credits](exposure.md#data-credits-and-spatial-conventions) apply. Modified ECMWF IFS grid metadata via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Run the public checks with Python 3.12, offline, from the repository root.

```sh
python research/airport_chart.py
python -m unittest discover -s research -p test_airport_screen.py
```

The full replay needs the original private station archive and the [station screen environment and maps](station_screen.md#reproduce-the-screen). It opens the archive read-only. Keep the private report in `data/experiments/airport-screen-v1`. It preserves the design digests, receipts, masks, offsets, exclusions, script hashes and package versions. No additional downloads are needed.

```powershell
$python = "data/experiments/exposure-v1/env/Scripts/python.exe"
& $python research/airport_screen.py --save
& $python research/airport_screen.py --csv matches
```

Use `airports`, `pairs` or `totals` for the other tables. A separate implementation searched the original sorted airport reports by timestamp, reconstructed station availability from the raw downloads and checked the four aggregate tables. Independent tile indexing, shoreline crossings and spherical distance calculations agreed on the land and coastal classifications for all 33 unheld locations. Raw reports and intermediate series remain private.
