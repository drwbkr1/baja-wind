# Do the coastal stations report at the same time?

**December 15, 2026 UTC · Exploratory availability study.** The ENSB and SNQL archive channels had enough simultaneous reports in **13 of 16 three-day windows**. A [follow-up location check](coastal_identity.md) found conflicting positions for SNQL. These counts establish timing overlap only. At Ensenada the catalog positions of two instruments about 5 km apart shared one forecast point in a December check. A future comparison could ask how often a single forecast misses a meaningful local difference.

We have **no verified forecast errors from these instruments**. We have yet to confirm the wind units at San Quintín, the averaging periods, sensor heights, exposure, source independence or terms for further use. Neither series enters a model, a campsite recommendation or the [winter benchmark](protocol.md).

## What the archive contains

We checked the [CICESE Laboratorio del Nivel del Mar minute archive](https://redmar.cicese.mx/meteoro/graph/datos_emmc_goes.php) on December 15 UTC. Its download page gives times in GMT and warns that the reports arrive without quality control. We used the archive keys from the download links. These can differ from the names in the [weather catalog](https://redmar.cicese.mx/meteoro/graph/lista_met.php). The separate [La Paz network](station_screen.md#which-stations-need-follow-up) remains unverified.

The [inventory](summary/coastal_inventory.csv) covers eleven Baja entries, including two channels at San Felipe. We set aside three marked inactive on the download page. Their blank counts mean we did not count their files. For each of the eight others we checked how many dates had a daily file link and how many three-day windows had all three links. Those counts are upper bounds on usable coverage.

| Archive channel | Dates listed out of 56 | Windows listed out of 16 | Reason to include or set aside |
|---|---:|---:|---|
| ENSB | 56 | 16 | [Ensenada](https://redmar.cicese.mx/DATOS/ENSB/Readme_ENSB_2023_2024_2025_2026.txt) lists wind speed in m/s |
| SNQL | 56 | 16 | [San Quintín](https://redmar.cicese.mx/DATOS/SNQL/Readme_SNQL_2025_2026.txt) lists wind speed without a unit |
| SNFL | 56 | 16 | [Field guide](https://redmar.cicese.mx/DATOS/SNFL/Readme_SNFL_2025_2026.txt) marks both wind fields inactive |
| CSLB | 43 | 8 | Too few complete windows |
| STRB | 13 | 3 | Too few complete windows |
| GROL | 12 | 3 | [Field guide](https://redmar.cicese.mx/DATOS/GROL/Readme_GROL_2025_2026.txt) marks speed active but says wind is unmeasured under direction |
| BLAN | 3 | 1 | Too few complete windows |
| SNFV | 0 | 0 | [Active wind fields](https://redmar.cicese.mx/DATOS/SNFV/Readme_SNFV_2025_2026.txt), no listed files for these dates |

## Which hours overlap?

We used the eight weeks from October 5 through November 29, 2026. We saw directory listings, instrument notes and one example day at each selected station before writing the [design](coastal_minutes_design.md). Monday through Wednesday and Thursday through Saturday form two windows per week. Sundays count only for the directory screen. We used the fixed 16:00–23:59 UTC research window for comparability with the [station study](station_screen.md). The atlas uses local time for Daytime comfort.

Across 96 daily files we checked 132,813 rows for station, date, seconds and schema. Within the study hours we checked fields 16 and 17 for direction and speed. We retained zeros and excluded two conflicting reports at 23:59 UTC on October 26 and 28 in SNQL. Neither channel triggered the flat daytime check. No reported daytime speed or direction fell outside the numerical screen. Gaps in the timestamps still matter. The speed range from zero up to but excluding 100 is a check for unusual codes in the original numbers. We made no unit conversion or physical interpretation.

**21,521 of 23,040 possible minutes** had matching timestamps with a usable speed field at both stations. We counted an hour when at least 45 minutes matched, a day when at least six of its eight hours qualified, and a window when all three days qualified. Requiring a direction in the range 0–360 as well gave identical counts. We did not verify the direction reference or the meaning of a zero direction.

| Minutes required in common | ENSB hours | SNQL hours | Common hours / 384 | Days / 48 | Windows / 16 | Excluding first week / 14 |
|---|---:|---:|---:|---:|---:|---:|
| **45** | **359** | **379** | **355** | **43** | **13** | **12** |
| 30 | 363 | 379 | 359 | 43 | 13 | 12 |
| All 60 | 350 | 353 | 330 | 42 | 12 | 11 |
| Minute zero alone | 362 | 380 | 359 | 43 | 13 | 12 |

The three windows that fell short under the main rule began October 5, October 12 and November 23. The first two had gaps in ENSB and the third in SNQL. Excluding the first week removes the example date we saw before fixing the design. Even the strictest rule met the original threshold of 12 out of 16 across the full period. This is one selected pair during one season. Repeated minutes, days and threshold choices share weather and reporting outages.

See the [overlap counts](summary/coastal_overlap.csv) and [Python exercise](learning.md#16-do-two-stations-report-at-the-same-time). In the CSV, `available_minutes` counts simultaneous minutes before the hourly rule. The `both` rows require speed and direction. The `minute_zero` rule checks only the reading on the hour.

## How do the catalog positions compare?

The two download catalog positions are 163.4 km apart. They meet the 200 km research limit and exceed the planner's default 100 km search radius. This calculation is conditional on the catalog. The SNQL chart puts the channel near a different reference station, so its actual geographic group remains unresolved.

| CICESE position | Closest archived location | Distance | Land grid point |
|---|---|---:|---|
| Ensenada | Presa Emilio López Zamora, Ensenada | 4.99 km | Shared |
| San Quintín | San Quintín pilot station | 6.48 km | Different |

We keep stations within 10 km or sharing a model point in the same geographic group. Neither position expands the number of groups. Selecting the nearest grid point instead of land changed the CICESE Ensenada point only. These checks used [Open-Meteo IFS grid metadata](https://open-meteo.com/en/docs/single-runs-api) for December 14 at 12 UTC, with no weather fields requested. They do not establish the grid returned in autumn or the accuracy of either selection. The [earlier grid study](grid_choice.md) found that the apparent benefit of switching depended on La Paz.

First resolve sensor identity, height, wind averaging and clock conventions, exposure and permitted use. Preserve the dam station for its planned evaluation. A future design could then measure simultaneous coastal and inland wind differences on fresh dates with a common forecast point. It should keep both instruments in the same spatial fold and check the actual grid on each date. The present screen compares only the two CICESE time series for availability.

## Reproduce the counts

Run from the project root with Python 3.12. A public checkout can run synthetic tests and the exercise without network access or private data.

```sh
python -m unittest discover -s research -p test_coastal_minutes.py
python research/coastal_minutes.py --coverage-only --csv inventory
python research/coastal_minutes.py --coverage-only --csv support
python research/coastal_minutes.py --save
```

The two CSV commands read a private snapshot under `data/experiments/coastal-minutes-v1`. For a separate authorized acquisition, `--coverage-only --fetch` requests only missing source files for the fixed study. The script checks the design, catalog, field notes and set of daily file hashes. Review source changes separately. Directory listings can grow. A fresh request cannot guarantee the original snapshot.

The full command also needs two grid responses and the [original archive](station_screen.md) with its fixed roster and 61 receipt records. It opens that database read-only, verifies catalog positions and returned forecast points, and leaves reserved outcomes unscored. The private `review-*.json` stores per-window counts, source URLs, retrieval times, hashes, diagnostic totals and geographic checks. The original 115 responses arrived from 03:55 to 03:57 UTC on December 15. A separate SQLite calculation checked the file listings, timestamps, duplicate conflicts, overlap and all four hourly rules. The standalone coverage run reproduced both aggregate tables.

**Credits and scope.** Minute reports, channel notes and public station positions from [CICESE, Laboratorio del Nivel del Mar](https://redmar.cicese.mx/meteoro/graph/datos_emmc_goes.php). This private availability review publishes original methods and aggregate counts. Access to the files establishes no permission to redistribute observations, train a model or run a live feed. Existing station metadata credits are in the [station study](station_screen.md). Grid comparisons use modified ECMWF IFS metadata via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
