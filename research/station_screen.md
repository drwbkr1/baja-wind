# Where could we test coastal forecasts next?

**December 15, 2026 UTC · Availability study.** Reserve Ensenada's dam station for a future test of forecasts at a new location. It supplied enough observations to compare with three northern stations. Santa Rosalía also passed the historical screen but lacked a qualifying partner within 200 km. Neither station enters the current [winter study](protocol.md).

### How much new evidence would we gain?

Each cell shows the number of three-day windows with enough simultaneous observations, out of 16 possible in autumn 2026. The table shows each pair once. A dash means the pair falls outside 200 km or the row and column describe the same station.

| Station | Rosarito | San Quintín | San Felipe | Todos Santos |
|---|---:|---:|---:|---:|
| **Ensenada** | **16** | **16** | **16** | — |
| **Santa Rosalía** | — | — | — | — |
| San Quintín | — | — | 16 | — |
| La Paz | — | — | — | 13 |

The 48 additional comparisons all depend on one instrument. Only the Rosarito comparison lies within 100 km of Ensenada. None pairs two new locations. At 200 km, the largest set of recurring pairs that share no station group grows from two to three. One such set uses Ensenada–Rosarito, San Quintín–San Felipe and La Paz–Todos Santos. Shared weather can still affect all three.

| Maximum distance from coast | Additional candidates | Recurring pairs within 200 km | Pairs involving a candidate | Maximum pairs without group reuse |
|---|---:|---:|---:|---:|
| 5 km | 2 | 3 | 2 | 2 |
| 10 km | 2 | 5 | 3 | 3 |
| 20 km | 2 | 5 | 3 | 3 |

At 5 km the screen excludes San Quintín, removing two comparisons. At the main 10 km limit, 77 of 80 pair windows had sufficient observations. Requiring all 24 simultaneous readings in an additional check leaves 72 windows, including 46 of the 48 involving Ensenada. These counts measure the opportunity to compare station reports. They say nothing about how often a forecast would win.

Use [station results](summary/station_screen.csv), [pair counts](summary/station_pairs.csv) and [distance checks](summary/station_counts.csv) with the [Python exercise](learning.md#9-how-many-new-places-do-48-comparisons-represent).

### Which stations need follow-up?

- **Presa Emilio López Zamora, Ensenada** had 448/448 usable hours. Its position agrees within about 10 m with a [historical EMA table](https://www1.cenapred.unam.mx/SUBCUENTA/15a%20SESI%C3%93N%20ORDINARIA/Vulnerabilidad%20de%20estructuras%20puentes/00%20ACTIVIDAD%201/Actividad%201.%20Recopilacion1.pdf#page=56). That table lists 32 m elevation and the current catalog lists 45 m. The sources may share a lineage. The dam setting warrants a check of sensor height, surrounding terrain and nearby structures before interpreting its wind as beach exposure.
- **Santa Rosalía, SMN** had 441/448 usable hours. At the cutoff its last accepted speed was from December 12 at 15:50 UTC. The historical result survives that interruption. Availability for a new test remains uncertain. The nearest similarly named Mexican entry in the [NOAA station history file](https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv) was over 4 km away. A shared name cannot establish the same sensor.
- **Santa Rosalía, SEMAR** is a different record about 32 km away. The [SEMAR description](https://meteorologia.semar.gob.mx/meteorologia/rosalia.htm) agrees with that entry's position and 3 m elevation. The nearby surface posting differs by about 34 m. Flag it for review and keep the feeds separate.
- **Cabo Pulmo** also exceeds the surface discrepancy limit. The [autumn experiment](exposure.md) explains why the shoreline matters here. The new screen leaves all previously fixed station lists intact.

The [CICESE La Paz catalog](https://ualp.cicese.mx/condiciones-ambientales-observadas-en-la-bahia-de-la-paz/) lists 2025 file periods for El Mogote and Isla Ballena even though the summary table ends earlier. Two direct requests for the catalog timed out. The indexed table alone cannot confirm downloadable reports, the wind averaging period or simultaneous coverage for the study dates. This network contributes zero stations to these totals. A future check should verify the files, clock, units, sensor siting and permissions before incorporating any measurements.

A [follow-up study](coastal_minutes.md) found overlapping northern reports in a separate CICESE minute archive. The two stations fall within existing geographic groups. The original inventory below stays fixed.

A [separate clock comparison](airport_screen.md) identified Loreto airport as a possible partner for Santa Rosalía about 173 km away. Only three of 16 windows supplied all 24 paired readings within five minutes under the exploratory matching rule. Loreto airport shares a forecast point with two earlier diagnostics.

### Accounting for the original 34 IDs

| First reason or retained role at 10 km | IDs |
|---|---:|
| Identity hold | 1 |
| Airport with different reporting schedule | 6 |
| Insufficient hours or early coverage | 4 |
| Constant or nearly all-zero readings | 2 |
| Position mapped offshore or on an island | 3 + 1 |
| Beyond the coastal limit | 6 |
| Catalog elevation outside the lowland range | 2 |
| Surface and catalog elevations differ by over 25 m | 2 |
| Retained reference stations | 5 |
| Additional candidates | 2 |

Each ID appears once. Blank hours indicate an excluded feed. Zero hours indicate a screened feed with no usable speed. Of 33 IDs without a hold, 29 distinct forecast points remained. Three Loreto IDs shared one point. Linking by proximity as well left 28 groups. These are checks on redundancy. Even distinct instruments may share source data, forecast inputs and regional conditions.

## Screen design

This is a retrospective search for candidate stations in the existing archive. We had already seen the autumn pilot, the six-station exposure results, station metadata, approximate shoreline distances and coverage summaries. We wrote these rules before computing the combined screen. No new forecast errors enter selection. No station is enrolled by this exercise.

Use the 34 public IDs recorded at setup. Take receipts strictly before December 15, 2026 at 01 UTC. Apply all current identity holds first. Keep the six airports for checking shared grid points but separate from station comparisons because their reporting minutes and observation rules differ. Verify coordinates against the original catalog, observation headers and the five archived forecast responses. Require a stable returned model point. These issues are a check on geography in December. They cannot prove the cell used on an earlier or later date.

### First reason to set a station aside

1. Exclude held IDs, then airports. Use only the rolling Mexican network reports for the remaining steps.
2. Require 80% of the 448 daytime speed slots from October 5 through November 29 and at least 20 usable days per UTC hour in the first four weeks. Apply the [station clock and revision rules](protocol.md#timing-and-quality). Flag at least 95% zero speeds or three consecutive dates with all 24 daytime readings identical.
3. Require the position to be on the contiguous peninsula and within 10 km of the sea. Compare 5 km and 20 km as sensitivity checks. Screen by the full-resolution level-one GSHHG shoreline. Treat islands and points mapped offshore separately.
4. Use catalog elevations from 0 to 100 m as a lowland screen. Flag an absolute difference over 25 m between the nearest Copernicus surface posting and the catalog. A zero surface posting within 250 m of the mapped coast also needs review. A surface model includes structures and may use a different datum. These flags prompt siting review. They cannot locate an anemometer.
5. Identify past study stations and points sharing their forecast cells or within 10 km of them. Group stations linked by either criterion, including indirect links. Exclude held IDs from grouping. Keep the original six visible as references and any other previously examined locations as diagnostics. A candidate for expansion needs a different group from the ten pilot IDs and the extra San Felipe comparison. Grouping reduces obvious overlap but cannot establish independent sensor lineage or weather.

### Three-day opportunities

Within each screen, combine eligible reference stations and additional candidates. Require different groups, at most 200 km straight-line separation, and six or more simultaneous usable hours on each of three dates. Use days 1–3 and 4–6 of each of eight Monday weeks. Count a recurring pair if at least 12 of its 16 windows qualify. Report the counts at 100 km too. Separate comparisons with one new endpoint from pairs with two new endpoints. Count how many pairs could be drawn at once without reusing a group. Hours, windows and pairs all share weather. This exercise counts observation coverage without scoring wind forecasts, estimating travel times or changing winter enrollment.

The thresholds are exploratory choices for finding candidates to investigate. Preserve all exclusion reasons and raw receipts privately. The public results contain station IDs, screening outcomes and aggregate counts. They exclude raw reports, model fields, geographic profiles and all campsite data.

## Reproduce the screen

Use the [station screen](station_screen.py) with the original private archive and the [optional Python environment](exposure.md#reproduce-the-experiment). The public tests and learning example run without the archive. The first command below retrieves missing files only. A cold start requires about 206 MB of public geography data. Omit `--fetch` for offline use.

```powershell
$python = "data/experiments/exposure-v1/env/Scripts/python.exe"
& $python research/station_screen.py --fetch --save
& $python research/station_screen.py --csv stations
& $python research/station_screen.py --csv pairs
& $python research/station_screen.py --csv counts
```

The script checks the original roster, 61 archive receipts and their payloads. There are two catalogs, five IFS issues from December 13 at 18 UTC through December 14 at 18 UTC, and two reports per unheld Mexican network ID. Retrieval times, URLs and hashes identify this snapshot. It rebuilds the 16–23 UTC hours in memory from accepted reports. A newer station hold can remove a location even if it previously qualified. The archive connection is read-only. No winter outcomes or campsite files enter this script.

For each location, take the nearest elevation sample and measure distance to the nearest shoreline segment on a local plane. Longitude distances scale with the cosine of station latitude. The largest connected land polygon in the study bounds contains the peninsula. A second computation using spherical arc distances, direct polygon crossings and independent tile indexing gave the same classifications for all 27 sites. The shoreline can miss small structures or place a coastal instrument just offshore. Check the site before interpreting any such discrepancy.

The private `data/experiments/coastal-coverage-v1/screen-*.json` includes the station availability masks, overlapping days, geography groups, all flags, provenance and script hashes. The archived screen design had SHA-256 `4612047cc1c7666ba45f31c6ffbf2fe52a46c8d0099c6b3aff758c3480b4db46`. This is an internal development record. The stricter 24-hour check and historical metadata comparisons are follow-up diagnostics. In the report, count a complete window when all three `common_by_day` values equal eight for the specified days.

The CSV field `min_days_per_hour` gives the smallest number of usable days across the eight clock hours during the first four weeks. In the distance checks, `mixed` means exactly one new endpoint, `both_new` requires two, and `disjoint` is the largest number of recurring pairs that can be chosen without using any geography group twice. Compute it separately for each row. Adding the subgroups' maxima can overcount.

**Sources.** Mexican station reports and metadata via [SMN, CONAGUA and SEMAR](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php), [IEM airport catalog](https://mesonet.agron.iastate.edu/geojson/network/MX__ASOS.geojson), modified ECMWF IFS grid metadata via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Terrain and shore checks use 19 Copernicus DEM GLO-90 tiles and GSHHG 2.3.7. The [geographic source credits and terms](exposure.md#data-credits-and-spatial-conventions) apply. The supplemental NOAA catalog was accessed December 15 UTC for identity review only.
