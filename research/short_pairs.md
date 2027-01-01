# Can nearby stations tell us which beach will be calmer?

**Stage 171 · January 1, 2027 UTC · Availability study**

**We found no pair within 50 km that met the existing criteria for a comparison between two distinct coastal areas.** One pair passed the reporting and coastal checks. The two La Paz records are 7.56 km apart and share a forecast point. They can help investigate variation within one area. They cannot supply a new area for testing transfer.

The atlas now explains siting concerns under **See more → Wind → Nearest station**. A station can have a recent report and still lie well inland, be on an island or have uncertain exposure. The [map and report times](operations.md#station-distances-for-a-move) help you check the context. Reports leave the wind forecast and your saved plan unchanged.

[Design](short_pairs_design.md) · [All 24 pairs](summary/short_pairs_overlap.csv) · [Station checks](summary/short_pairs_sites.csv) · [Counts](summary/short_pairs_counts.csv) · [Python lesson](learning.md#171-where-did-the-nearby-pairs-go)

## Where did the pairs drop out?

The [previous comparison](outing_transfer.md) had no station pair closer than 76.6 km. We took the 34 IDs in the original catalog and kept the existing CABOS location hold. Of the remaining 33, 25 had at least one neighbor within 50 km. We also repeated the count with the 28 recent IDs available at the January 1 checks at 00:03:41 and 13:36:10 UTC. Eighteen of those had a neighbor in the same layer. Distances are great-circle separations between catalog positions.

Each row keeps only the pairs that survived the preceding row.

| Requirement | All pairs | Both stations recent |
|---|---:|---:|
| Within 50 km | 24 | 14 |
| Recurring overlap on the main clock | 15 | 9 |
| Both pass their individual reporting checks | 13 | 9 |
| Both pass the coastal siting checks | 1 | 1 |
| Different geographic groups | 0 | 0 |

Of the nine recent pairs with recurring overlap, eight lost at least one endpoint to the siting checks. Two shared the same inland reservoir station. Looking at each comparison separately would exaggerate how many independent places we have. Even before testing siting, at most three of those nine pairs can be chosen without reusing a geographic group.

## What counts as overlap?

We reused October 5–November 29, 2026 and reports received before December 15 at 01 UTC. Each day contributes eight hourly targets from 16 through 23 UTC. A window needs at least six paired readings on each of its three dates. Monday–Wednesday and Thursday–Saturday give 16 windows. Twelve qualifying windows count as recurring. Sundays count only for hours and days. A complete window has all 24 matches.

For two Mexican network feeds we require both in the target minute. For airports we take the nearest routine report within 20 minutes of the hour. For an airport and a Mexican network station we select the ten-minute mark closest to the airport report, taking the earlier one on ties. We select by time before checking availability. A missing scheduled reading stays missing. For two airports we select independently. Paired reports must be at most five minutes apart at minute precision. We reuse the [original airport rules](airport_screen.md) for units, timing, ambiguous reports and exclusions.

| Clock rule | All recurring pairs | Recent recurring pairs |
|---|---:|---:|
| Earlier ten-minute mark on ties | 15 | 9 |
| Discard halfway reports | 9 | 7 |
| Both in the actual forecast minute | 7 | 5 |

La Paz supplied 412 of 448 paired hours on the main clock. Thirteen windows qualified and eight were complete. It had **zero** matches in the actual target minute. A station report at 15:40 can agree in time with an airport reading while still being 20 minutes early for the forecast. See the [earlier La Paz study](shared_cell.md) for a separate test using a subset of these dates.

## Why the map matters

We required 80% individual coverage and at least 20 observations per target hour in the first four weeks. We retained the [prior checks](station_screen.md#screen-design) for constant readings, peninsula land, proximity to the coast, elevation and agreement between the catalog and terrain map. These checks flag issues worth investigating. A shoreline pixel cannot locate the instrument.

- **San Felipe.** The two IDs are 4.29 km apart and had 14 complete windows. The maritime station falls just offshore on the shoreline map. Both archived SIVEA headers agree with its catalog position. The indexed [SEMAR station description](https://meteorologia.semar.gob.mx/dirmet/estaciones/felipe.html) gives an 8 m site elevation matching the catalog, but the listed position is about 1.59 km away. We converted the published degrees, minutes and seconds and used the same distance formula. The page returned HTTP 503 on direct retrieval. The indexed listing lacks a confirmed effective date and instrument crosswalk. Treat this discrepancy as unresolved. Keep the original pin and flag it for review.
- **Santa Rosalía.** The SMN and maritime entries are 32.35 km apart. They supplied 13 qualifying windows. The [earlier catalog review](station_screen.md) found a difference of about 34 m between the maritime site's catalog elevation and the nearby surface estimate. This is the only recent pair to pass recurring overlap and individual reporting in separate groups with just a surface mismatch as its geographic flag.
- **Loreto.** The two nearby SMN feeds are only 0.51 km apart but shared 113 target hours and three qualifying windows. Their [different histories](loreto.md) make substituting one for the other particularly risky.

The [SEMAR network description](https://meteorologia.semar.gob.mx/leermasredestaciones.html) describes UTC and wind in knots. The archived SIVEA files used here explicitly label speeds in km/h. We did not apply a second conversion or merge reports from those services. Confirm sensor heights, averaging intervals, effective dates, measurement lineage, conversion and permitted use before treating these records as independent observations for calibration.

## What is ready?

**Availability counts** are reproducible for these IDs and dates. **A distinct-area validation** is blocked under these geographic and reporting rules. **Instrument independence** remains unresolved. The 33 IDs cannot establish a count of independent instruments. Repeated weather, nearby instruments and shared model inputs can all make records dependent. The data do not measure wind at a campsite.

We checked the model points returned for five original December issues and the January 1 00 UTC issue. These checks cannot establish the forecast grid on every past or future date. To avoid geographic overlap, we linked any stations sharing a point or within 10 km, including indirect connections, before dropping inactive IDs. The tables retain every pair and list separate flags. The design followed previous work on these dates. No forecast errors were evaluated, Ensenada remains reserved and no winter results were examined.

## Reproduce

Run `python -S -m unittest discover -s research -p test_short_pairs.py` from the public checkout. The [script](short_pairs.py) needs the original read-only station archive and [geographic environment](station_screen.md#reproduce-the-screen). Run `data/experiments/exposure-v1/env/Scripts/python.exe research/short_pairs.py --verify` from the repository root on Windows. It checks original receipt and design digests, regenerates the airport tables, verifies the January checks and compares all three new aggregate tables. With a built atlas and Playwright Core, `node research/check_station_siting.js` exercises the station cards and map.

An independent calculation from the archived CSV files reproduced 32,256 pair and target checks across the three clock rules. It also confirmed the geography flags against the saved station reviews. In the [pair table](summary/short_pairs_overlap.csv), `coverage` and `siting` each require both stations. The `drop_` and `target_` columns describe the alternative clocks. In the [counts](summary/short_pairs_counts.csv), `disjoint` counts the largest set of between-group pairs that shares no group.

Station reports from SMN, CONAGUA SIVEA and Iowa Environmental Mesonet. Modified ECMWF IFS model points via Open-Meteo Single Runs, CC BY 4.0. Shoreline from GSHHG 2.3.7, Paul Wessel and Walter H. F. Smith. Produced using Copernicus WorldDEM-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA. All rights reserved. [Sources, terms and spatial conventions](exposure.md#data-credits-and-spatial-conventions).
