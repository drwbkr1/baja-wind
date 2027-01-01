# Which Santa Rosalía station are we looking at?

**Stage 172 · January 1, 2027 UTC · Location review**

**The atlas now leaves out the Santa Rosalía maritime entry when showing stations or computing distances.** Two SEMAR descriptions for the same WMO number put it about 32 km apart. The difference changes which places we could treat as separate geographic areas. The collector still captures the feed. The archive retains the original position and reports.

The [previous audit](short_pairs.md) found recurring coverage at two Santa Rosalía IDs. The maritime ID was a promising lead if we could explain a 34 m elevation discrepancy. Checking nearby terrain revealed that the uncertainty is large enough to affect the proposed study itself.

[Design](rosalia_design.md) · [Location comparison](summary/rosalia_locations.csv) · [Terrain counts](summary/rosalia_terrain.csv) · [Python lesson](learning.md#172-could-the-nearest-terrain-point-be-misleading)

## A conflict in the station records

The catalog acquired December 14, 2026 and the December 14 and 15 SIVEA file headers agree for each archive key. Those sources share a provider. Their agreement confirms what we downloaded, leaving the physical locations open to review.

| Record | Listed elevation | Distance to SMN pin | Distance to maritime pin |
|---|---:|---:|---:|
| STA_ROSALIA, SMN | 82 m | 0 km | 32.35 km |
| STA_ROSALIA_SEM, SEMAR | 3 m | 32.35 km | 0 km |
| SEMAR, Rosalia page | 3 m | 32.35 km | 4 m |
| SEMAR, Verde page | 31 m | 835 m | 31.74 km |
| NOAA, Hurricane Kay report | — | 374 m | 32.42 km |

Both the indexed [SEMAR Santa Rosalía entry](https://meteorologia.semar.gob.mx/meteorologia/rosalia.htm) and the [SEMAR page titled Palo Verde](https://meteorologia.semar.gob.mx/dirmet/estaciones/verde.html) identify Santa Rosalía as WMO 76252. The first agrees with the maritime archive position to rounding. The second places the station near the SMN location. Its latitude punctuation is ambiguous. Reading the final component as seconds gives the row above. Dropping it entirely puts the point 940 m from SMN, still within the study’s 10 km grouping radius.

We checked the indexed descriptions on January 1, 2027. Direct downloads returned HTTP 503. Neither description establishes effective dates for this feed. The [National Hurricane Center’s Hurricane Kay report, page 13](https://www.nhc.noaa.gov/data/tcr/EP122022_Kay.pdf#page=13) gives a rounded position near SMN for 76252 and marks a September 2022 wind report as ten minutes. That historical event gives context. It cannot establish the averaging period or instrument identity for either 2026 record. An earlier [station history check](station_screen.md) also found that matching on the locality name was insufficient.

## Could the surface grid explain the mismatch?

At the maritime archive coordinate, the nearest GLO-90 surface point gives **37.00 m**. Interpolating the surrounding four postings gives **36.88 m**. Both are well above the 3 m catalog entry. At the SMN pin, the two methods give 70.84 m and 73.16 m, both within 25 m of its 82 m entry. The mapped coastline lies about 4.68 km from the maritime pin and 0.60 km from SMN.

We then checked every surface posting inside each radius around the maritime pin. The original screen allows an absolute difference of at most 25 m. Here that means an elevation from −22 through 28 m.

| Radius | Peninsula postings | Surface range | Within 25 m |
|---|---:|---:|---:|
| 90 m | 3 | 36.54–37.79 m | 0 |
| 250 m | 25 | 34.75–39.15 m | 0 |
| 500 m | 102 | 29.94–42.56 m | 0 |
| 1,000 m | 412 | 24.64–47.98 m | 32 |

The mismatch survives a different interpolation method and every tested posting within 500 m. Some farther postings meet the threshold. These circles overlap. They measure sensitivity to placement and cannot be counted as independent observations or used to move the pin.

At the alternative Verde location, the nearest posting gives 30.52 m and interpolation gives 23.19 m. Both are consistent with the 31 m listing under the same tolerance. The Verde point is about 190 m from the mapped shoreline. Its agreement with the surface cannot tell us which location produced the readings. These are surface heights that can include structures. The catalog’s vertical reference and the sensor height remain unresolved.

## What changes for camping and research?

The maritime location would be in a different geographic group from SMN under one listing and in the same group under the other. We cannot count it as independent evidence for comparing two places. We also cannot establish that both IDs measure the same wind. The original availability totals remain historical. Keep the maritime entry out of new geographic comparisons until a dated station history ties the feed to its instrument, location, elevation and wind reporting convention.

The atlas builds a single station list for the map, [camp details and move comparisons](operations.md#station-distances-for-a-move), and optional meter timing. Affected camps explain why the nearest mapped station may be farther away. A missing alternative leaves no distance or automatic station reference. The separately cataloged SMN entry remains available when recent. The manual meter options, saved check-ins, comfort scores, relocation rules and frozen winter protocol are unchanged.

## Reproduction and limits

The [script](rosalia.py) checks the frozen catalog, receipt metadata, original header fields, terrain tiles and shoreline hashes. It uses the public degree, minute and second values for the descriptions as location hypotheses only. It never assigns measurements to either hypothesis. The NOAA row is a distance check only. We used the original WGS84 point grid, a sphere of radius 6,371 km for separations, and the original local shoreline distance approximation. Calculations use unrounded elevations and coordinates. No station speed values, winter results, private trips or reserved comparisons entered the study.

From the public checkout, run `python -S -m unittest discover -s research -p test_rosalia.py`. With the original [geographic sources and environment](station_screen.md#reproduce-the-screen), run `data/experiments/exposure-v1/env/Scripts/python.exe research/rosalia.py --verify`. An independent calculation using TIFF transforms, spherical distances and polygon crossings reproduced all 12 distances, 10 height estimates, five shoreline distances and 20 terrain summaries. The offline atlas check is `node research/check_station_siting.js` with Playwright Core installed.

Catalog and headers from SMN, CONAGUA SIVEA. Shoreline from GSHHG 2.3.7, Paul Wessel and Walter H. F. Smith. Produced using Copernicus WorldDEM-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA. All rights reserved. [Source and license notes](exposure.md#data-credits-and-spatial-conventions).
