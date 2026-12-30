# When does a second wind pick help with the drive?

**Keep alternatives available for access problems. Leave the choice to the driver.** We found passing backups when the first drive also passed. We never found a passing backup after a measured failure of the first drive. Several of those failures had an alternative whose road distance we couldn't determine.

The atlas now [compares road tests on each row](operations.md#compare-another-drive). A camp can gain plenty of comfortable hours and still require more driving than that forecast improvement justifies.

## How much can we actually compare?

The [original autumn road study](road_choices.md) found no opening where its screened OpenStreetMap graph could measure both the leading pick and a second drive. Keeping the original pins and weather, the national graph supplied both lengths for all four Monday openings with multiple candidates and 12 of 15 on Tuesday through Thursday. The definitions of the graphs and their endpoint allowances differ. A mapped distance does not establish which graph better describes a real trip.

The following results use a 100 km direct search and the stricter national test. This test allows unpaved rural links only within 15 km of either pin, with road vertices within 1 km of each pin. It assumes setup by noon on day one. A group contributes one opening per eligible starting camp and forecast, including stays and searches with no comparison.

| Group | Openings | Wind moves | Multiple choices | Lead and another mapped | Lead failed | Of those, unresolved | Both lead and a backup passed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Autumn Mondays, free stays | 184 | 17 | 4 | 4 | 1 | 1 | 2 |
| Autumn Tue–Thu, free stays | 552 | 39 | 15 | 12 | 4 | 3 | 6 |
| December, free beaches | 512 | 25 | 4 | 4 | 2 | 1 | 1 |
| December, all beach fees | 512 | 39 | 14 | 14 | 2 | 1 | 9 |

From **Multiple choices** onward the denominator is openings with at least two wind-qualified drives. Comparable requires only one mapped alternative. For example, the failed Monday choice had two alternatives. One was over its cutoff and the other lacked a road match. We could compare the first two drives but could not resolve the third.

All December results reuse the [16 original forecasts](parking.md). The two fee filters overlap. Autumn uses eight development weeks and the [previous simulation clock](drive_design.md). Autumn stays last three days and December stays five. The same weather, routes and dates recur. Keep the groups separate.

## Would the same backup qualify 12 hours later?

Choose the shortest passing alternative by tested kilometres, retaining wind order on ties. Make that choice before inspecting the next forecast. Keep the destination, original dates, setup time, preferences and distance unchanged. Require the immediately following 12-hour issue and matching forecast cells, with both camps' days still ahead at receipt.

| Group | Selected backup | Distinct drives | Still qualifies | Falls short | Missing next issue | Too late |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Autumn Mondays | 2 | 2 | 0 | 2 | 0 | 0 |
| Autumn Tue–Thu | 6 | 4 | 4 | 2 | 0 | 0 |
| December free beaches | 1 | 1 | 0 | 0 | 1 | 0 |
| December all beach fees | 9 | 5 | 0 | 2 | 4 | 3 |

Only two of the nine December all-fee backups had a usable next issue. Both fell short. No later issue could check the lone free beach backup in time. We cannot estimate the reliability of switching from those counts. The recheck measures forecast agreement only.

## What mattered?

Allowing broader use of unpaved rural roads raised passing alternatives from one to three openings for December free beaches. In one opening all mapped drives were over their distance cutoffs under the stricter rule. Both fit under the broader rule. Changing the surface assumption changed the leading drive too.

Expanding both endpoint allowances to 3 km removed the unmatched alternatives in these groups. That can omit more of the actual drive. No tested scenario produced a passing alternative when a measured leader failed. No selected backup saved at least 10 km while retaining as many comfortable hours as a passing lead. Moving setup to 3 PM or rounding kilometres up left the main grouped outcomes unchanged. No actual trips, permissions, road conditions or winds at the camps were measured.

## Reproduce and audit

- The [design](backup_design.md) records which results were already known. One historical pin had moved in the current roster. The private autumn rebuild uses all 23 original eligible pins and checks the 174 directed pairs within 300 km against a separate reverse graph. All 696 scenarios matched, including gaps. December uses the two [frozen national map files](reach.md).
- [JavaScript](backup_study.js) runs the planner at the frozen opening time. [Python](backup_study.py) independently calculates local dates, ranks and outcomes from the hourly forecasts, including the autumn clock change. It checks 1,760 opening records and 926 mapped candidate trials across all settings, including single choices. Repeated trials are code checks. The earlier public autumn opening counts and December first-choice outcomes must also match.
- With the private national road archive and historical inputs, use `python research/backup_study.py --build-maps` once to reproduce the historical maps. Then run `python research/backup_study.py --verify`. Add `--save` to retain detailed rows privately. These commands leave the operational map files, forecasts and saved plans untouched. The [Python exercise](learning.md#75-did-a-backup-still-qualify) needs only the public table.
- In the [grouped CSV](summary/backup.csv), `local` applies the rural road restriction and `motor` permits broader use. Complete, partial and none describe road coverage among multiple-choice openings. `rescue` requires a known first-drive failure and a passing alternative. `unresolved` counts known failures with no measured passing backup and at least one missing alternative distance. `lead_unknown` requires a passing backup with unknown lead distance. `broader_restores` is reported only for the paired noon tests rounded down. The pass, fail, missing, late and incomparable columns partition follow-ups of selected backups.
- Fuente: [INEGI, Red Nacional de Caminos 2026](https://www.inegi.org.mx/programas/rnc/#descargas). Weather from ECMWF IFS via the [Open-Meteo Single Runs API](https://open-meteo.com/en/docs/single-runs-api). Public weather-derived counts under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
