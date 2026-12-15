# Which wind station is this?

**December 15, 2026 UTC · Metadata review.** Keep the CICESE minute reports outside forecast scoring, model fitting and camp advice. We can reproduce the [overlap of reports](coastal_minutes.md), but the location printed on the San Quintín weather chart is **503.01 km** from the location in the weather and download catalogs. A weather model evaluated at the wrong point could appear to have a large local error.

## Follow the code through the links

The [weather list](https://redmar.cicese.mx/meteoro/graph/lista_met.php) and [minute download catalog](https://redmar.cicese.mx/meteoro/graph/datos_emmc_goes.php) agree on the coordinates and weather directories for all three rows. We followed the linked weather charts and compared the [separate tide listing](https://redmar.cicese.mx/meteoro/graph/) as a diagnostic. We chose Santa Rosalía for that comparison after seeing the San Quintín discrepancy. These pages share a publisher and can share metadata errors.

| Weather label → archive | What the linked weather chart says | What changes in the research sample? |
|---|---|---|
| ENS → [ENSB](https://redmar.cicese.mx/emmc/webm/emmcx.php?nvar=now&nsta=ENSB&nday=2&R=1) | Ensenada position agrees | Both positions put the dam station 4.99 km away. |
| SNQ → [SNQL](https://redmar.cicese.mx/emmc/webm/emmcx.php?nvar=now&nsta=SNQL&nday=2&R=1) | San Quintín name, coordinates about 30 m from Santa Rosalía's STRB catalog position | The catalog point is 6.48 km from the San Quintín reference. The chart point is 0.91 km from a different reference at Santa Rosalía. |
| STR → [STRB](https://redmar.cicese.mx/emmc/webm/emmcx.php?nvar=now&nsta=STRB&nday=2&R=1) | Santa Rosalía name, no coordinates in the header | The catalog point is 0.93 km from the Santa Rosalía reference. No chart position is available to compare. |

On the tide page the SNQN row has the same position as the SNQL chart. The STRN row is 504.98 km from the STRB catalog point and its data link also names SNQN. ENSM agrees with the Ensenada catalog. We inspected these legacy links as text only. A duplicated link or a mislabeled header could explain part of this. The evidence cannot establish a sensor swap, the physical position in autumn or which station supplied any reading.

**What this changes.** The earlier result of 13 out of 16 three-day windows counts simultaneous reports in two files identified by their archive channels. The reported distance of 163.4 km between the two catalog entries remains a calculation on those entries. Do not use it to establish the distance between instruments. The San Quintín pilot instrument in the [station study](station_screen.md) is a separate record. Its location and eligibility have not changed.

## Is a shared forecast cell worth investigating?

Ensenada remains a candidate. The [previous geography check](coastal_minutes.md#how-do-the-catalog-positions-compare) put the dam and the ENSB catalog point in one IFS land cell for the December 14 12 UTC issue. The [ENSB guide](https://redmar.cicese.mx/DATOS/ENSB/Readme_ENSB_2023_2024_2025_2026.txt) identifies speed in metres per second. The [SNQL guide](https://redmar.cicese.mx/DATOS/SNQL/Readme_SNQL_2025_2026.txt) and [STRB guide](https://redmar.cicese.mx/DATOS/STRB/Readme_STRB_2025_2026.txt) identify wind speed but omit its unit. The three guides mark fields 16 and 17 as active under Vaisala. A manufacturer and one-minute reporting cadence do not establish the model, sensor height, averaging interval, direction reference or whether the timestamp starts or ends that interval.

The [SMN description of automatic stations](https://smn.conagua.gob.mx/es/observando-el-tiempo/estaciones-meteorologicas-automaticas-ema-s) lists wind instruments generally. We still lack the dated installation and measurement details for this specific dam station. Confirm the position, elevation reference, height above ground, obstacles, timing and identity of both wind streams. Check for shared upstream data and recheck the actual IFS cell in each future run. Keep both instruments together in any geographic validation split. Reserve the dam outcomes until the design is fixed. Do not use the San Quintín channel for spatial work until the conflicting metadata are reconciled.

## Source and permitted scope

- **Identity and authority.** CICESE's Laboratorio del Nivel del Mar maintains the catalogs, weather charts and channel guides linked above. They document the published metadata. They cannot independently verify their own field installations.
- **Access and rights.** The nine HTTPS pages responded without authentication or payment between 17:31:40 and 17:31:51 UTC on December 15, 2026. The download page warns that incoming reports lack quality control. The notice about requesting historical GOES data concerns a separate archive. We found no explicit terms on the reviewed pages resolving use of these minute series for training, redistribution, retention or scheduled ingestion. No such use is approved by this review. Verify applicable terms, attribution, access limits and permitted derivative uses before expanding scope.
- **Provenance and integrity.** The [checker](coastal_identity.py) retains private source URLs, UTC timestamps, byte counts and SHA-256 hashes. For charts it reads only through the station widget links, before the time series. The download catalog and three channel guides matched the original private snapshot. The independent distance calculation used the catalog and chart headings and a separate spherical distance formula.
- **Fitness and privacy.** This check uses public station metadata and the original archive's geographic reference, excluding the held source. No private locations were sent. No chart readings, raw pages, campsite coordinates or travel history are in the public results. Neither the [winter protocol](protocol.md) nor operational collection changed.

## Reproduce the check

The [public table](summary/coastal_identity.csv) and [Python exercise](learning.md#25-is-a-missing-location-a-match) work without private files. `chart_closest_channel` compares the chart position with the three CICESE catalog entries. The two nearest-station columns instead use the 33 unheld reference records in the original archive. `nearby_groups` compares the sets of existing geographic groups within 10 km of each version of the position. Those reference groups already account for common model cells and nearby stations. We did not request new forecast points or assign a new instrument to a group. Blank distances mean missing positions.

```sh
python -m unittest discover -s research -p test_coastal_identity.py
python research/coastal_identity.py
python research/coastal_identity.py --save
```

The last two commands need the nine private receipts under `data/experiments/coastal-identity-v1` and the original station archive. They read metadata only. The last also saves a private report named by its content hash. The optional `--fetch` fills missing metadata pages only. A changed field guide, download catalog, weather link or unexpected schema stops the comparison. Live pages may change. Preserve the original snapshot and review later versions separately. Do not substitute the tide directories for wind files.
