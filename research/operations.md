# Running the research archive

The station archive and site list serve different purposes. Instrument reports let us check forecasts against observations. The campsite list records leads and access questions. Nearby stations can have very different wind exposure.

## Capture and recovery

Run `python research/collect.py` from the project root. The command is designed for a local six-hour schedule. One initial call is enough to create a private SQLite database in `data/archive`. The project owner's installation uses a device-local Codex schedule. Other installations need their own scheduler. Keep the device and local runtime available for on-time captures. A sleeping device or unavailable provider can delay retrieval.

- The first call freezes a roster of public SMN and SEMAR stations from the two Baja states plus six IEM airports. The roster in the initial deployment has 28 Mexican network entries and six airport entries. Multiple stations in a locality may represent related observations.
- Each call requests eligible [ECMWF IFS runs through Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), allowing six hours for publication. The initial call loads four cycles. When recovering from downtime, each call requests up to eight missing cycles, prioritizing the newest and rotating older failures. Only requests that pass validation commit a forecast. Run time, receipt time and target hour are distinct.
- Requests cover leads 0 through 167. During commissioning the 06 and 18 UTC cycles yielded wind speeds through hour 144. Later missing values stay null. Full 00 and 12 UTC cycles must provide all 168 speeds and directions. The first gust may be absent. Native time steps and gust windows vary by product. Consult the [IFS documentation](https://open-meteo.com/en/docs/ecmwf-api) before interpreting the hourly series.
- Once per UTC date, capture a rolling report from each [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php) station and one batch of routine [IEM airport reports](https://mesonet.agron.iastate.edu/request/download.phtml?network=MX__ASOS). Start with 90 days and normally refresh seven days. Use longer windows on the first of the month and after delays of six days or longer. SIVEA's rolling window limits recovery after long outages. New reports can also revise old observations.
- Missing fields remain null. Speeds and gusts are in km/h and directions in degrees from north. Airport speeds are converted from knots. SIVEA screening retains speeds through 150 km/h and gusts through 200 km/h. These limits are screening choices. Raw payloads retain all original values. Conflicting duplicate station timestamps in one download are excluded from the normalized table.
- A station gets a flag if it lacks a valid speed in 24 hours or its valid speeds in 48 hours are all zero. These checks do not establish calibration or site quality. Collector errors, pending forecast gaps and flags on any of the six pilot sites cause nonzero exit. Other station flags remain visible in `status.json`.
- Retrying skips completed keys and reattempts missing ones. Avoid simultaneous writers. Run `python research/collect.py --verify` to check the database, downloads, [forecast values](#checking-forecast-values) and [observation history](#checking-observation-history). Use SQLite's backup API for a consistent backup when a writer might be active.

## Weekly campsite study

The [study](weekly.md) uses the normal atlas refresh. It makes no additional weather requests and has no separate schedule. The original installation has already frozen its inputs. The public checkout can run synthetic tests without the private data. The one-time command `python -S research/weekly_review.py --prepare` requires the matching December roster, roads, cache and release sources. Enrollment closes January 10, 2027 at 12 UTC.

Run `python -S research/weekly_review.py` to inspect the eight Monday issues, January 11 through March 1, 2027. The first status is the opening, the second is the update. The optional last status describes prior evidence.

* **Pending** means no capture yet and time remains. **Ready** requires a private receipt linked to the confirmed build. **Roster** or **grid** excludes an issue with changed inputs. New sites can appear in the atlas without joining the fixed sample.
* **Unsealed** means an incomplete record exists. A fresh confirmed build can still capture within the window. Leave earlier files intact. **Missing** means the deadline passed without a seal. A second line distinguishes a late receipt, a late build, a timely build without a seal, or no matching build evidence. Those labels describe recorded build history and cannot establish why a device missed a refresh.
* A difference in live map estimates is reported separately. Both forecast checks use the frozen map. The normal app keeps its current map and all personal settings.

The ordinary builder records Monday 00 issues from 06 until strictly before 16 UTC. It records Monday 12 issues from 18 until strictly before 04 UTC Tuesday. A failed optional capture leaves the installed atlas usable. If capture fails, check storage and the build log with `python research/atlas_history.py`. Within the time window a normal rebuild can retry recording a complete cached issue. Never copy a recovered forecast into a missed slot or edit a receipt.

Keep `data/experiments/weekly-camps-v1/`, `data/sites/forecasts/` and `data/sites/builds/` private and together in backups. The study needs the original batches and completion records. After March 2, 2027 at 04 UTC, run `python -S research/weekly_review.py --score` with Node available. This checks the committed predictions against the frozen planner and writes a private, write-once result. A mismatch stops evaluation. Preserve the original files for diagnosis.

## Is collection due?

Run `python research/inspect_archive.py --check` from the project root. The check reads a consistent snapshot of `wind.sqlite3` and the current UTC clock. It needs no connection, skips the hourly coverage calculation and leaves the database and `status.json` untouched. Use `--folder PATH` to inspect another archive. The full inspector shows the same summary before the coverage results.

**Forecast cycles due now** counts every missing accepted forecast from the archive’s first configured initialization through the latest eligible issue. A 06 UTC run becomes eligible at 12 UTC. A rejected response remains due even if saved in quarantine. The inspector shares the collector’s request order and eight-cycle limit. Deferred cycles count toward the total. The next eligibility time tells you when another issue enters the queue. The local scheduler has its own clock.

**Daily observation requests** reset at midnight UTC. The six airports use one IEM request. Each other station has its own daily key. A held source can be due for inspection again on a new date. Once the collector records the hold for that date, the inspector lists it separately. The accepted receipt count excludes that held response.

**Forecast backlog at that attempt** is historical. For example, at 00:34 UTC on December 15 the previous attempt showed zero. By 16:47 UTC the 00 and 06 UTC runs were due. Manual collection recovered both at their actual receipt times. At 16:48 UTC the next issue would become eligible at 18 UTC. No collector run is inferred from the passage of time.

| Exit from `--check` | Meaning | Response |
|---|---|---|
| 0 | No requests due and the last attempt finished successfully, possibly with a known non-core hold | See the regular inspector for station flags and `collect.py --verify` for integrity. |
| 1 | Cannot establish the queue, for example because the archive lacks the first issue setting or contains future receipts | Check the selected archive, UTC clock and setup. The full inspector can still show coverage for older archives. |
| 2 | Work is due or the latest attempt needs review | Review the latest errors and core flags. Check whether a collector is running before manual recovery. |

The full inspector preserves its usual exit behavior. It can display an incomplete run successfully. A zero queue cannot establish that the schedule launched a task, that all forecast rows are intact or that the next provider request will succeed. Check the scheduler’s run history alongside the actual receipts to establish unattended operation.

### Report age at download

Run `python research/inspect_archive.py --check` to see **Core report times at download**. The inspector uses receipt metadata for the six core stations. Each time is UTC. A station can send an old report in a newly downloaded file. A file already on disk can also be many hours old because station downloads run once per UTC date.

**Core speed timestamps now** separately counts stations with a nonmissing speed in the last 24 hours at the time you check. It uses the latest revision, includes zero, excludes future timestamps and omits held stations. This count can fall between daily requests even when the last collector attempt was clear. If the queue is empty, check again after the next daily download. Only the latest collector attempt determines the recorded core flags.

The advisory subtracts the latest unconflicted report time **in the file** from the file's actual receipt time. A delay over six hours prints both timestamps and the lag. **Advanced** means this file includes a later timestamp than the previous accepted file, even if it still lags. **Same time as before** and **earlier than before** refer only to the newest timestamp. Individual observations may have changed. Missing, empty, malformed or future-dated records are reported as unavailable. A location hold takes priority.

The next collection also records `core_report_advisories` in the completed run, console summary and private `status.json`. The field can be absent in older runs. It describes the latest accepted file per station. A failed new request still appears in `errors`. Check whether the latest report advances on the next scheduled download. Preserve the original file and record any missing hours. A retry skips accepted daily keys.

This clock can advance even if the latest row has no speed. Continue checking `core_flags` for missing or all-zero speeds. The advisory leaves exit codes, recovery, station eligibility, scoring and forecast requests unchanged. See the [December replay](report_lag.md).

### Incomplete forecast history

The offline check includes the three most recently recorded IFS issues with missing required values. Repeated rejections of one initialization occupy one entry. Each entry gives the first and last incomplete receipt times, the latest gap and any accepted receipt for that exact initialization. A later issue can arrive while an earlier one is still missing. Use the queue above for all outstanding work.

The short report gives a single range only when **every requested station and all three fields** lack exactly the same consecutive leads through the required end. For 00 and 12 UTC starts, that end is lead 167. For 06 and 18 UTC starts, it is lead 144. An initial missing gust is allowed. For other gaps the report counts distinct combinations of field and missing hours. Use `python research/inspect_archive.py` to include the station errors. The original full lists remain in `quarantine.info`. Timeouts and other errors from the latest attempt stay visible separately.

For example, the December 15 12 UTC issue first reached the collector at 18:00:30 UTC with hours 73 through 167 missing in all three fields at all 34 panel entries. That is 95 missing hours per field at each location. No partial data entered the forecast table. A matching gap across the panel can be consistent with a run still being published. The gap alone cannot identify its cause.

The six-hour eligibility rule schedules a request. [Open-Meteo's update guide](https://open-meteo.com/en/docs/model-updates) describes delays between servers and recommends allowing ten minutes after reported availability. Check the actual receipt on retry. Use only the accepted download time for research eligibility. The station check covers a 168-hour request. The private atlas validates a separate 216-hour forecast.

## Recovery and station holds

Each collector invocation records a row in `collection_runs`, including a call when nothing is due. Use `started_utc`, `finished_utc`, `outcome` and the saved JSON report to compare runs. A `started` row with no finish is inconclusive. Check the process before retrying. An exception that aborts the run can leave yesterday's status file in place. Check the run ID and time. A completed manual invocation alone cannot demonstrate that the local scheduler fired.

- A forecast must pass all required lead, field, time, unit and geography checks before it enters `forecast`. If required values are null, the collector reports each affected station and field. The exact lead lists are in `quarantine.info` under `missing_required_leads`. Missing values after lead 144 on a short cycle and the initial missing gust are permitted. Never splice another issue into a gap.
- Rejected forecast and observation payloads stay in `quarantine_body`, compressed and keyed by SHA-256. The `quarantine` table records the source key, URL, retrieval time, digest, reason and details for each rejection. A retry can accept a later complete response at its actual receipt time. The original rejection remains available. A network error without a response has only an event record.
- A coordinate conflict for a named SIVEA station places its full history on hold. The first new conflict is an error. Later reports for a known hold are kept separately, including when the earlier coordinates reappear. No new values enter `observation` for a held station. The original archive stays intact. Use `located_observation` for geographic analyses and apply the same exclusion to other station joins. Resolve the location and affected dates from independent metadata before any release of a hold.
- The Los Cabos station `CABOS` has a standing hold because overlapping reports with identical measurements came with locations about 29 km apart. It is distinct from `CABOSANLUCAS`. A known non-core hold is shown explicitly and can coexist with a zero exit. Core flags, unresolved forecast cycles and download or validation errors require attention. A hold is never a successful observation download.
- Run `python research/collect.py --verify` to check integrity and accepted and quarantined digests in read-only mode. Run `python research/inspect_archive.py` to see the latest collector outcome, accepted runs, quality screens and overlap. Both commands accept `--folder` pointing to a directory containing `wind.sqlite3`. Neither provides proof of site representativeness.

To test restoration, create a fresh directory outside tracked files. Use the SQLite backup API to copy the original, verify the copy and compare its source digests, counts and times. Keep one untouched backup. Exercise recovery only on another copy before making changes to the working archive. A test replay must never be presented as an actual provider receipt.

### Checking forecast values

Run `python research/collect.py --verify` between collections. The offline command opens a read-only SQLite snapshot. It checks database integrity, foreign keys, accepted and quarantined response hashes and the set of forecast rows. Then it rebuilds each accepted station forecast in memory, one issue at a time.

The audit checks the station sequence, request URL, initialization, plausible UTC receipt time and number of non-null speeds against the archive's current request format. The parser checks the provider's units, clock, grid positions and required fields. Each stored row must match the resulting station, lead, target time, grid coordinates, speed, direction, gust and source key. An optional missing gust or a missing hour beyond the short-cycle horizon must remain null. The row total includes those hours.

If a value differs, the command reports the issue, station, lead and column. Stop using the affected rows, keep the original download and inspect a backup before attempting repairs. The audit does not modify or refetch anything. If the collector changes its request format, preserve and test the earlier format for existing issues.

This comparison can detect a changed database value when the downloaded file is intact. The audit and collector share a parser. A consistent error in that parser could pass. A plausible timestamp alone cannot prove the time of receipt. The [winter study](protocol.md) retains its own enrollment and scoring checks.

### Checking winter training coverage

Run `python research/fit_coverage.py` for [matched days at each study hour](fit_coverage.md). This separate, read-only audit uses only the four fitting issues, station metadata and fitting-period receipts. It does not download, fit or score. A clear queue and a recent report can coexist with gaps at the same hour on successive days.

- `--cutoff 2026-12-30T12:00:00` uses only receipts strictly before that UTC time. The default stops at the earlier of the current time and January 25, 2027 at 00 UTC. The UTC cutoff applies before selecting revisions. Current identity holds apply to all dates, including replays. A new hold can change a prior report and warrant investigation.
- `--verify` checks the December 30 noon replay against a fingerprint of its receipt history, holds and individual availability records, then compares both public tables and the figure. `--save` adds a private report under `data/experiments/fit-coverage-v1` with file digests, receipt references, the forecast schedule and a reason for each station hour. Equal reports share a filename. New results leave existing reports intact.
- **Open dates** include weeks whose noon deadline is pending, target minutes still ahead or unfinished, and missing hours for which no later report has arrived. A **gap** falls between timestamps in one accepted station file. **Uncovered** means a later report exists without that span, or follow-up ended without a match. A missing speed, conflicting report, early receipt, identity hold or ineligible forecast gets its own reason. Only a valid minute 00 speed in an eligible week counts as a match.
- **Margin** is matched days plus open dates minus 20 at that hour. A negative value means remaining dates alone cannot close the gap. Later revisions can still change prior coverage before the fitting cutoff. Check receipts and [observation history](#checking-observation-history) before diagnosing an outage. Keep the original target clock and retain missed issues.

For January 4 and 11, check the 00 UTC run after it becomes eligible at 06 UTC and before the strict 12 UTC deadline. Use the [collection queue](#capture-and-recovery) to check for missing runs or rejected responses. The existing schedule remains responsible for routine downloads. A catch-up after noon cannot qualify that week's training forecast.

### Tracing gaps in winter training

Run `python -S research/fit_gaps.py --verify` to reproduce the [December 31 morning check](fit_gaps.md) at 00:10 UTC. It checks the diagnostic design and the original training history, then compares both public tables and the figure. If the fingerprint changes, investigate source history and identity holds before relying on the comparison.

Run `python -S research/fit_gaps.py --save` after a later download to follow the original 16 missing hours by station and target time. This reads only the training inputs. The default stops at the earlier of now and January 25 at 00 UTC. To replay an earlier check, pass an exclusive UTC receipt cutoff such as `--cutoff 2026-12-31T12:00:00`. New private records under `data/experiments/fit-gaps-v1` preserve earlier results.

The collector requests a longer history on the first UTC day of the month. In the follow-up, count original gaps at a station with a later long response, those spanned by such a file and those with a timestamp in the target minute. A timestamp can still lack a qualifying speed. Check the current match status separately, including revisions from shorter downloads. Retain the original receipt times and the training deadline.

### Checking observation history

Run `python research/collect.py --verify` to check every accepted daily observation download. The second output line counts first reports, revisions, unchanged repeats and excluded conflicts. A report here is a station and exact UTC timestamp, even when some measurements are missing.

| What the collector receives | What the audit expects |
|---|---|
| First report for this station and time | One row linked to this download, even for a delayed report |
| Same speed, direction and gust as the last version | No additional row |
| Any field changes, including missing to zero or a return to the original value | One additional row linked to this download |
| Identical copies within a file | A single comparison |
| Conflicting copies within a file | Exclude that station and timestamp from this file. Retain any older version |

The audit checks each request against the station panel and allowed download windows. It checks UTC dates, receipt order, plausible elapsed days, accepted row counts, conflicts and the latest timestamp. A download can finish after the date on its key. A logged success must have a receipt by the time of the event. A receipt can survive an interruption before the event gets written.

For each report the audit looks up the stored version and its predecessor by station, timestamp and source key. It compares wind speed and gust in km/h and direction in degrees. A final row count catches extra versions, including rows tied to unrelated downloads. Only one download needs to fit in memory at a time. The command never writes a repair or requests a new report.

On archives with quarantine records, a recorded location conflict or held response must have a corresponding station hold. The audit checks that held stations have no rows in `located_observation` and no newly accepted downloads after detection. **First reports include held history.** A clean result leaves the hold in place. Older archives without quarantine keep their original schema.

If verification fails, preserve the files, stop using the affected history and compare the reported source, station, timestamp or field against a known backup. Preserve both copies during investigation. An internally consistent archive can still have a missed collection, a faulty sensor or an incorrect time supplied by the source. Check [collection status](#capture-and-recovery) separately. For what a forecaster knew at a particular time, use the actual receipt cutoff. The [Python example](learning.md#35-which-reading-was-available) shows why an eventual correction can give the wrong answer.

## Reading the database

`data/archive/wind.sqlite3` uses UTC timestamps without an offset. The `raw` table retains gzip-compressed responses, URLs, SHA-256 digests and retrieval times. The `panel` key's JSON info maps station IDs to source coordinates. The `events` table records per-source attempts. The `observation` table stores new or changed values. Its `latest_observation` view selects the most recent version per station and timestamp. Use that view to evaluate eventual outcomes. For any predictor derived from reports, limit revisions by actual retrieval time before the decision.

```sql
SELECT f.init_utc, r.fetched_utc, COUNT(f.speed_kmh) AS speeds,
       SUM(f.valid_utc > r.fetched_utc AND f.speed_kmh IS NOT NULL) AS future_at_capture
FROM forecast f JOIN raw r ON r.key = f.source_key
GROUP BY f.init_utc, r.fetched_utc
ORDER BY f.init_utc DESC LIMIT 8;
```

Only future targets at capture can support prospective verification. Earlier targets are useful for retrospective analysis. Score the exact issued decision separately. The collector does not issue travel advice. The [first Python lesson](learning.md) explains how to count matches without treating overlapping forecasts as separate observations.

## Private campsite roster

Keep the canonical roster at `data/sites/campsites.csv`. It uses UTF-8 and a header row. Each row needs the following columns.

```csv
id,name,state,region,coast,lat,lon,precision,fee_status,fee_detail,overnight_evidence,access_notes,source_url,source_date,check_url,checked_on,kind,review,forecast_point,shore
```

- Use stable IDs prefixed with `bc-` or `bcs-`, states BC or BCS and Pacific, Gulf or Inland. Store WGS84 decimal degrees. A `site` point identifies a named facility or reported pin. An `area` point is a geographic reference only. Neither guarantees access.
- Optionally add an `access_alert` column. Leave it blank unless the sources identify a specific issue travelers should check before deciding. Use one line of up to 90 characters and explain the evidence and action in `access_notes`. A warning alone cannot make an ineligible location available.
- `free_verified` means an operator advertises free camping or RV parking. `free_reported` records traveler evidence. `paid`, `variable` and `unknown` keep other arrangements distinct. Overnight permission, vehicle suitability, required purchases, protected-area charges and stay length need separate confirmation.
- Use `kind` values campground, host, dispersed or overnight. Set `review` to check_local, confirm_host or hold. Hold indicates a specific unresolved concern. These categories describe leads, not a booking or permission.
- Cite the primary source in `source_url`, identify its date or mark it undated, put additional URLs in `check_url` separated by vertical bars, and keep the review date in ISO format. Preserve contradictory evidence.
- Leave `forecast_point` blank or omit the column to keep a pin out of weather requests. For published locations, set it to `rounded` to include both coordinates rounded to 0.01° in requests to Open-Meteo. Rounding still reveals the general location. Keep personal travel history separate. Names, notes and IDs stay local.

- Set `shore` to `beach` when the source identifies a beachside location. Use `other` or leave it blank otherwise. A coastline, lagoon, bluff or waterfront town alone is insufficient. The tag identifies the setting. It never authorizes driving or sleeping on sand.

Use the optional [shoreline check](roads.md#checking-beach-pins) when reviewing new beach leads. Check the source's intended location first. A surf break, campground entrance and permitted van parking area can each have a different pin.

## Top wind picks

**Top wind picks** starts with the next five full days and the Daytime score. One selector offers consecutive dates starting tomorrow, individual dates and later stays. The date span beside the title tells you what is being ranked. Use **More options** next to the search field for General ranking, coast, state, holds and pin precision.

Choose a card, map pin or location to expand the week in the list. Each column shows Daytime, General, daytime mean wind and peak daytime gust. Select a date for hourly detail or open **See more** for the chart, access evidence and sources. Select the same row again to collapse it.

**Picks first** promotes the three numbered locations above a free-first list. **Nearest first** uses the search center when set, otherwise the current camp. **Highest score** sorts every visible location by the displayed whole score. Within a tie, numbered picks lead in map order, followed by other eligible camps, short stops or host arrangements, then holds. A higher score can still put a location marked **Short stop**, **Ask host** or **On hold** at the top. These locations stay out of new plans. Use **More options → Hide holds** to remove holds.

The [offline order check](check_order.js) needs a complete local atlas received within 17 hours of initialization, Playwright Core and Chromium. Run `node research/check_order.js` to compare both metrics across all 28 date ranges in fresh browser contexts.

The [offline road layer](roads.md#displaying-roads-in-the-atlas) shows major roads by default. Zoom in for smaller roads. The top-right **Menu** holds the forecast clock, scoring explanation, ties, station switch and sources. Open **Nearest station** at the bottom of the wind panel to check the last report and locate the station. Its timestamp, receipt time and station check are distinct. The layer uses recent reports from a completed collection snapshot and excludes location holds. A point comparison requires the same model issue. These reports never alter scores.

Under **Nearest station**, check the distance, report age and any location warning before opening the card. **Far from camp** means over 50 km from the pin. Open **Report times** to compare when the nearest station measured wind, when the collector received it and when the layer was checked. A station inland, on an island, at the waterline or at a different elevation may have very different exposure. Even a station without a warning may have different shelter. Hover over a station cross on the map to read the siting caution.

**Another station** appears only when a second station within 50 km adds [coverage](camp_stations.md). If the nearest fails the location check or its report is over six hours old, look first for a station passing the coastal checks with a report at most six hours old. If none qualifies and the nearest has a siting warning or an archived report, allow a report under 24 hours old. Within each tier choose the closest station. Test the original distances and times before rounding. Read the age beside each name. Both stations may cover the same area.

**Show other station on map** draws a line from camp to that station. It leaves the nearest station, meter timing and saved decision unchanged. When **Starred only** is active, either map button explicitly offers to turn it off. Reading the card keeps the filter intact. The card rechecks ages while open. It hides the extra option if the clock, camp assignment or location checks cannot be verified.

These [siting notes](short_pairs.md) depend on a reviewed station list and a matching catalog, including names and coordinates. A changed roster or missing review table removes the notes. Station times, map links and campsite forecasts still work independently. Earlier reporting gaps and the January 1 availability snapshot do not determine which stations appear today.

The [Santa Rosalía review](rosalia.md) found conflicting positions for the SEMAR entry. The builder leaves `STA_ROSALIA_SEM` out of the map, nearest-station distances and automatic meter reference. The collector still accepts its reports under the original identity checks. A camp where it would have been the closest recent station shows **Nearest mapped station** and an explanation. Check the new distance before drawing any conclusions about local wind. If no other station is available, the atlas omits the distance and station link. The SMN entry `STA_ROSALIA` remains separate.

The optional meter clock can now suggest :40 instead of :45 when SMN becomes the nearest mapped network. You can still choose either target manually. Previously saved check-ins and plans stay intact. Restore the maritime entry only after verifying dated records that tie the feed to a location and reporting convention.

Only campgrounds and dispersed camps marked `check_local` with a usable forecast qualify. A hold, short parking stop or host arrangement stays out of the picks. **Free beach camps** additionally requires a beach tag and `free_verified` or `free_reported`. See the expanded camp and its details for fee and pin evidence. An **Area pin** can cover several approaches or parking areas. A **Site pin** may come from a visitor. Check the vehicle entrance, permitted overnight parking and any fees separately. Held locations remain searchable with their forecasts and the reason for review.

Rank by the displayed whole-number score. Ties favor free beach camps, then other free camps, site pins, and finally stable IDs. Show one representative per returned forecast grid point. Pause ranking when the forecast is stale, missing or failed, for the partial date, and when sites span different local dates at midnight. The atlas still displays available saved forecasts.

A high rank means relatively favorable forecast wind within this search. Small score gaps can be forecast noise. Browsing picks never changes a saved plan.

### Searching the map view

Zoom or drag the map until some matching locations are outside the view. Tap **Search this area** to limit the numbered wind picks, map pins and locations list to the camps in the rectangle. A pin counts by its center, even if its number sits to one side. Your dates, fees and other filters still apply. Select **Free beach camps** before or after searching.

The orange count shows how many locations match. More camps can appear in the list than on the numbered cards, particularly when they share a forecast point. If nothing matches, zoom out or move the map and search again. The map works offline even when wind rankings are paused.

Dragging, zooming and resizing leave the searched area fixed. A dashed border marks its edges. **Fit** brings it back into view. Tap **Search this area** again to use the new view. Tap the orange count or **Map area ×** beside the wind picks to clear the rectangle while keeping your center and zoom.

Opening **Near a camp** replaces the area search. Close Nearby and turn off **★ Starred only** to start a new area search. Other map layers keep their own settings. The rectangle has no effect on the planner's driving radius, your current camp or a saved plan. Search bounds last only in this tab until cleared or reloaded.

Run `node research/check_map_area.js` with a complete local atlas, Playwright Core and Chromium for an offline check. The [December comparison](map_area.md) measures which broad choices were in view at two zoom levels and screen sizes.

### Searching near a camp

With **Current camp** set, the top cards show direct distances from that camp. Tap **Near my camp** by **Top wind picks** to narrow the cards, map and locations list to 100 km by default. You stay beside the picks. This shortcut uses your current camp even if you have a different camp open. Your dates and existing filters still apply.

The orange button shows the active radius. If you change the center, the button names it and the cards measure from there. Choosing another current camp leaves an active search centered where you put it. Tap **×** on the radius to clear it without moving the map. To search around your new current camp, tap **Near my camp** again.

**All fees** can put a paid camp first while the trip panel checks free alternatives. Choose **Free beach camps** to apply that filter to both the cards and a new preview. The [December replay](pick_distance.md) compares the first card with the actual preview. Run `node research/check_pick_distance.js` with the local atlas, Playwright Core and Chromium for an offline check in isolated browser profiles.

Choose **Near a camp** or **Nearby** at the top of the map. The search starts around the open camp if it qualifies for planning. Otherwise it uses the current camp if set. Choose another from the north-to-south list or expand any eligible camp and choose **Search nearby**. The default radius is 100 km. Choose 25, 50, 100, 150, 200 or 300 km.

When the list sits below the map, the active search appears just above the results. Use **Near** to change the center, pick a new distance to widen or narrow the search, or choose **Clear** to remove the radius. The map and top wind picks update together. Changing the center puts the closest matches first. Changing only the distance keeps your sort order. Neither action moves your current camp or replaces a saved plan.

The orange ring marks your center. The dashed outline shows the search boundary. Opening another card, pin or tie leaves the center fixed. Use **Search nearby** on that camp to move the center. Each distance measures a straight line from the center to the pin. The filter uses the full distance before rounding. Area pins can be approximate and a road trip around a bay or across the mountains can take much longer than the map suggests.

Try **Free beach camps** in the fee menu and **Next 3 days**. The nearby bar changes color and shows the center, radius and number of matching locations. Use its controls to change the search without leaving the map. The center can win if it meets the filters. Its orange ring remains even if a filter hides the camp. If you typed its name, choose **Clear search text** to see other nearby camps. **Clear radius** removes the distance filter. **Reset** clears browsing filters and returns to five days while keeping your current camp and saved plan.

The search works offline with the saved catalog, even when wind picks are paused. The atlas does not save the search center or request device location. The [relocation planner](#stable-relocation-plans) has its own starting camp, radius and travel checks. A new first card leaves a saved plan unchanged. The [weekend replay](local_picks.md) shows how often the first card changed and changed back.

For an optional offline browser check, run `node research/check_nearby.js` after building the atlas, in an environment with `playwright-core` and its Chromium browser available. This uses a fresh browser context and checks eight viewport widths.

### Counting forecast points

Open **Forecast coverage** below the radius when available. **2 camps share 1 forecast point** means the weather model gives both camps the same wind series. A headland or local shelter could still make them feel different. Separate points can also have the same rounded score.

The count includes every camp that can be scored for the selected dates and measure, even beyond the three cards. The location count includes matches regardless of forecast availability. A hidden center contributes to neither the scored camps nor the forecast points.

With fewer than two points, the atlas checks each larger radius up to 300 km. If one adds a point for the same dates and filters, you can see the distance and coast of the nearest camp using a new point. Select the button to widen just the radius. The search can still end with a single point if it started empty. A paused forecast, conflicting local dates or insufficient coverage can prevent a comparison.

**Opposite coast** marks a Gulf camp when the center is on the Pacific, or a Pacific camp when starting on the Gulf. Use the coast filter to stay on one side. The [coverage study](nearby.md) found that switching coasts could make a distant camp appear attractive before accounting for the drive. Check the actual route and compare the trip separately. Browsing a wider radius leaves the planner settings and saved decision alone.

### Comparing a whole stay

For a weekend, select the Friday–Sunday range under **Later stays** when it fits in the outlook. Each full local day gets equal weight, including on a clock change. The atlas averages each score before rounding. A multi-day comparison requires complete wind and gust forecasts at each camp for the whole window, including nights. The menu offers only windows that fit. The atlas never shortens the requested stay.

The **See more** window shows the average Daytime and General scores, the number of daytime hours at 80 or above and the lowest daily score for the selected measure. **20 of 24 daytime hours at 80+** means 20 of the 24 daytime hours on a three-day stay. This count always uses 9 AM–5 PM, even when ranking by General. A strong average can hide a windy finish. The expanded week shows these winds for each date.

In **See more**, select **Lowest Daytime score** or **Lowest General score** to inspect the lowest day. The first minimum wins an exact tie. An underline marks each compared date. Exploring other days leaves the comparison unchanged, including when comparing just one day. **Reset** and reload return to the next five full dates.

The [worked example](learning.md#36-does-the-first-day-pick-still-win) compares the leading camp for the first day with the leading camp for a three-day stay. Both are forecast comparisons before driving. Check stay limits, access, fees and travel time before making plans.

### Days below 80

Choose two or more dates. A top pick shows **No daytime hours at 80+** with the date, or the number of affected days if there are several. Expand any camp to find those dates in orange. Tap a gust below the seven-day outlook to open the highest forecast daytime gust on that date. Ties open at the earlier hour. Closing the chart keeps the selected stay.

The check uses your wind and gust preferences for the eight hours beginning at 9 AM through 4 PM local time. One unrounded score at or above 80 clears the date. Even when ranking by General, the note describes daytime only. An unmarked date can still have windy hours. The note disappears if the forecast is unavailable or the selected stay is incomplete.

This is a planning aid for [reading a multi-day average](low_days.md). It leaves card order, saved plans and the criteria for a major change in the forecast alone.

Before relying on an unmarked day, check whether the higher scores fall after you arrive. In a [six-station check](day_flag.md), some days the speed forecast left unmarked had a reading over 9 mph in every daytime hour. The study could check sustained wind only. Gust intervals and conditions at the van remain uncertain.

### Other camps with the same forecast

**Same forecast as your camp** on a numbered card means the wind, gusts, direction and UTC times match your current camp for every hour of the selected dates, including nights. The card still checks your current camp when a browsing filter hides it. A shared forecast gives no wind advantage for moving between those two camps.

Expand a location and look below the seven-day outlook. **Same forecast as pick 1** means the first card represents this forecast point. From that pick, open **Another camp with this forecast** to see the other name, fee and pin type. Select it to switch the expanded row and highlight its pin. This keeps your current camp, filters, dates and any saved plan.

The link appears only for other eligible camps in your results with a matching model point, timestamps, speed, gusts and wind directions throughout the selected stay. A missing hour, a different time zone offset or a paused comparison can hide it. A tie on the displayed score alone does not create a link. Compare road distances and access, and check local shelter. The [La Paz station comparison](shared_cell.md) illustrates why two locations with one forecast can report different winds.

Under the other camp's name, open **Compare water upwind of these pins**. For each daytime hour, this looks from each camp pin toward the same forecast wind source. The first kilometer uses GSHHG. Over 10 km, both GSHHG and OpenStreetMap must agree on which pin has more water and meet the 75% versus 25% rule. The [comparison](peer.md) counts strong differences, skips calm hours and identifies disagreements. It requires matching profiles and both maps placing both pins on land. It leaves scores unchanged. Use **See more → Wind outlook → Upwind** for the [separate comparison with the model point](#compare-the-upwind-shoreline).

When a strong contrast is present, use **Inspect a contrast** to select a date, hour, compass direction and distance. The bars show the water percentage at each pin on GSHHG. At 10 km the second number gives the OpenStreetMap result. **Same contrast** means the same pin still has substantially more water upwind after a one-step turn. **Maps differ** means the two maps no longer agree. A change can be as small as crossing the sampling threshold.

Choose the wind button for the selected hour to open the selected camp’s forecast at that exact time. Select the other camp’s name while the comparison is open to reverse the two rows and keep the same hour and distance. The two sites share those winds. Changing the displayed hour leaves the current camp and saved plan alone. The [station and camp study](pair_wind.md) explains why the atlas makes no local wind adjustment.

Run `node research/check_peers.js` with the private atlas, Playwright Core and Chromium to check both directions of each shared free beach pair, a saved watch, filters and forecast interruptions.

### When camps tie

If two or more camps share the highest displayed score for the selected dates and measure, open **Menu** and expand the tie under **Wind picks**. It includes every eligible leader in this search, even if the three cards are full. Select a name to open its forecast and locate its pin. The numbers on the map stay with the original cards.

**Shared forecast point** groups camps using the same model wind series. Two camps can share a point even if their actual exposure differs. The planner skips drives between them. Different points can also have equal scores because we round to whole numbers and give full credit to a range of calm conditions. Check hourly gusts, access and drive time before choosing between tied camps. Browsing this list leaves a saved plan intact.

### Finding beach camps

Select **Free beach camps** in the fee menu for leads matching the other filters. Check the breakdown of fee evidence and the number of approximate pins. The actual overnight space for a van may be farther inland. Choose **All fees** to clear that restriction.

Zero means no qualifying lead in this search. Where possible, **Include area pins** relaxes only **Site pins only**. The paid option or **Beach camps · all fees** keeps the same area and pin filter while showing other fee categories. The all-fees view can include uncertain prices. Both beach views exclude holds, hosts and short overnight stops.

The count works offline, even while new wind picks are paused. Two nearby camps sharing a forecast point count as two leads and get at most one wind pick. The relocation planner uses its own distance, travel and fee settings. Browsing paid beaches never opts a plan into paid alternatives.

## Stable relocation plans

Select **Current camp** on the home screen or expand a location and choose **Set current camp**. This stores a camp identifier in the current browser where possible. Clear it with the first option in the selector or **Clear current camp** in that row. The app never requests your device location. Browsing pins or changing a nearby search leaves the current camp alone.

The first preview looks within 100 km in a straight line from your current camp. With **All fees** on the map it starts with free camps. Choose **Beach camps · all fees** or use the button offering paid beach camps after an empty free beach search to include other beach options. The preview and **Review & save** now use that choice. Paid or uncertain fees appear beside the proposed move. Every specific fee filter applies to the alternatives, so you can look for a free beach while staying at a paid camp.

The destination name opens its row. If other filters hide the destination, the name opens **Campsite details** and keeps your search in place. With no current camp set, **Compare camps** opens the same planner without an origin. **Plan from here** in the details opens a separate comparison. **Daily comparison** shows the dates, scores, comfortable hours and alternatives.

### Why stay here?

When the home preview says **Stay here**, tap **Why?** beside it. The panel names the leading alternative under the planner’s fee and distance settings, which can differ from the first numbered wind pick. It shows the change in comfortable daytime hours before travel and every check that kept the drive from qualifying. The headline gives the first reason. Tap **Why?** again to close it.

**Before travel** appears when the alternative adds comfortable hours but misses the required Daytime gain. Compare the same local dates at each camp. An hour at 80 and an hour at 100 each count once. Daytime averages all eight hourly scores per date. The planner uses unrounded scores. A note explains when subtracting the displayed averages gives a different change.

If counting hours at 75+ or 85+ at both camps would reduce an otherwise sufficient hours gain below the minimum, the table gives one example. The decision always uses 80+. Setup time is handled separately below. [See the December comparison](hour_counts.md). With Playwright Core, Chromium and the private archive, run `node research/check_stay_time.js` for phone and desktop checks.

The same explanation appears under **Why stay?** in a new trip preview. **Comfortable hours vs. staying** compares 9 AM, noon, 3 PM and 5 PM setup on the first travel date, in the destination’s local time. Positive numbers are additional forecast hours at 80 or higher. Negative numbers mean a loss. Green means the gain still covers at least one hour per day on average. A move can clear that test and still fall short on wind. The text checks every whole hour, including times between the four examples. These examples never set a departure, change the recommendation or enter a saved trip.

Read each setup column from top to bottom. **First day** is the travel date. **All days** includes that day once and every day after it. Rust marks a loss and green marks a total that reaches the hours minimum. When the first day loses time and the trip gains time, the [arrival example](travel_day.md) uses noon if possible, otherwise the earliest displayed time with that pattern. Waiting dates count equally on both sides and drop out of this comparison.

The **Travel day** line in a trip preview follows the same cutoff as the total. Choosing a specific setup hour gives a single difference. Under **Check before leaving**, **Travel day only** compares the saved gain with the trial or updated gain when both full days are available. The check covers the entire 9 AM to 5 PM range for unknown setup, including late arrivals. Once the travel day begins, use the remaining-hours comparison.

A small Daytime gain falls below the 15-point minimum even before distance. Backtracking adds five points to the minimum. When the direct distance and hours allow a comparison, the panel also checks the [four road estimates](road_gaps.md) against the distance the wind gain supports. Incomplete map evidence stays labeled. Check the actual road and access before leaving. [Study and counts](stay_time.md)

The tiles show how many Daytime points moving would add or cost on each selected date. Green marks a gain of at least ten. Orange marks a loss of more than ten. The planner uses unrounded values. A tile marked **&lt;+10** fell just short of ten even though it would round up. A **&lt;−10** tile lost slightly more than ten. Days before a delayed departure are excluded. On a five-day stay, at least three days must gain ten points each. A large improvement on two days alone can still leave the planner favoring a stay.

Open the alternative’s card and [compare with staying](#comparing-an-outing-with-staying) to see what setup time would cost. The explanation leaves your map, filters and saved plan alone. It appears only for a new stay preview with a comparable alternative. Saved plans keep their original review and monitoring information. [Study](stay.md) · [Offline interface checks](check_stay.js)

### Comparing an outing with staying

Set **Current camp**, then expand another camp in the locations list or tap a numbered wind pick. Open **Compare with staying** below its seven-day forecast. This uses the current wind forecast, the dates above the map and your comfort settings, even when the planner suggests a different camp. The names at the top confirm the two places. Distance is straight from the current camp, including when you are searching around somewhere else.

For a new two-to-seven-day comparison, the selected camp now shows its own result. **Drive falls short** explains the first failed test, even if another drive works. The preview checks free camps by default when the map shows **All fees**. The 100 km limit uses your current camp as its center. Two sites at the same forecast point share a model estimate. Check their access separately.

If the wind tests pass, **Check this drive** opens the planner for this exact camp and dates, including your **Set up by** choice. A late time can still favor staying. Check the road distance, entrance and overnight permission before deciding. Opening the planner saves nothing. A new departure date clears the estimate. With a saved plan, the map keeps the outing comparison available without offering a competing drive. Use **Check before leaving** in the saved plan to review that drive.

The move cutoff can be earlier than the time to gain a single hour. On a three-day drive, even two extra hours fall short. The move needs at least three. [See the comparison](map_drive.md).

**Set up by** means the first full local hour available at the destination on the first date. **Unsure** shows the range from a 5 PM setup to a 9 AM setup. Choose 9 AM if already ready then or 5 PM if arriving later. Staying keeps the whole day. The drive assumes arrival that date and spends the time before setup on travel.

**Total hours** counts daytime hours scoring 80 or higher from 9 AM to 5 PM. **2-hour start** lets you compare days with any two of those hours in a row against days with both hours at a specific time. For example, with setup at noon a 10 AM outing at the destination misses the first day. The next day can still count. Choosing a start changes only the day count. All times are local to each camp.

**Extra hours require setup by…** gives the last whole hour on the first date when arriving ready would still leave at least one more comfortable hour than staying. The time stays visible if you try a later setup. It applies to total hours, independently of your two-hour outing. It appears only when arrival time makes the difference between gaining hours and tying or losing. The planner uses [stricter requirements](#what-justifies-a-move) for a move.

Expand **Road tests** under the result. If wind comparisons are paused or both camps share a forecast point, the road tests appear directly on the expanded card when available. The summary compares two one-way distances on the national road map with a 1 km allowance around each pin. The first permits unpaved rural roads throughout. The second restricts them to within 15 km of the camps. The 3 km row shows how sensitive the figures are to the entrance. When available, both checks include straight lines from each pin to the road. The map cannot tell you how fast you can drive. See [road surfaces](#compare-road-surfaces) and the [five-day replay](outing_road.md).

The comparison needs two eligible camps with distinct forecast points and complete forecasts on the same selected dates. It also works on a single future date. Changing the dates or either camp starts a fresh check. It leaves the saved plan and the planner's road and setup entries alone. Check the drive, access and fees separately. The [station comparison](outing.md) uses sustained speed alone. Run `node research/check_outing.js` with a complete local atlas, Playwright Core and Chromium for the offline interface checks.

### Why can the first wind pick differ from the suggested drive?

Wind picks follow the dates and filters above the map. With a current camp selected, the cards also show fee status. The preview shows its own dates and search limits. The map's nearby center, radius, text, stay type and pin filters are separate from the drive comparison. A site outside the map search can still qualify for the drive.

Choose a current camp and two to seven full dates. Look beside each fee for the first reason a drive falls short. **All fees** shows paid options on the map while the preview starts with free camps. **Outside free preview** explains that difference. A separate fee selection applies to both. A card that passes the wind tests can still finish behind a shorter drive. **Wind favors this · Check roads** flags a road concern. Open the named camp above the cards and check the route before deciding.

If every pick is too far away, one note covers the group. Try **Near my camp** at 100 km to narrow the map. When searching from another center, the card's direct distance uses that center and the preview limit still refers to your current camp. Two different sites can have the same forecast. Check the name in the preview for the exact destination, even when a filter hides it. The [December comparison](pick_fit.md) shows how often the cards included that camp.

**Menu → How picks work** gives more detail about the first pick. Card explanations clear for single dates, mismatched dates, unavailable forecasts or a saved decision. The cards keep their wind ranking and do not save a move.

A saved decision and its alerts take priority over the preview. Choosing a third camp can show a separate preview underneath. Selecting the [saved destination](#after-a-move) keeps attention on the stay there. Only an explicit save or replacement changes the decision.

**Compare dates** follows the two to seven days you chose in the wind picks. **Plan from here** uses that same stay. Selecting a single date lets you browse the wind. Use **Plan a stay** to choose at least two dates before saving a comparison. Starting **New comparison** from a saved plan keeps the length of the original comparison and starts it tomorrow. Choose a later range if you plan to wait again.

A named date or later range keeps its calendar dates while available in the open atlas. **Next 5 days** and the other relative lengths advance with the local date. Across the state boundary, a selected stay must fit the current camp's seven-day calendar. If it falls outside, choose matching dates. If the local day changes while you edit a drive, recheck the dates before saving. The atlas clears travel estimates when the departure changes.

You can choose two through seven days, a straight-line radius from 25 to 300 km (default 100), and travel direction. Open **More options** to change direction, restrict the coast or edit **Alternatives**. Choose **All camps** there to include beaches and other camps at any price. **New comparison** from a saved plan retains the previous planner filters and direction. Confirm your current camp each time.

Only campgrounds and dispersed camps marked `check_local` qualify. Alternatives must have complete forecasts for the same local dates at a different model point from the current camp. Incomplete current-camp data or an old or failed forecast prevents a new plan. With no comparable alternative, **Watch this camp** saves the forecast for review without issuing a stay or move recommendation.

### Wind at the current camp

Set a current camp to see **Camp forecast** below the comparison. This line uses the current forecast for that camp, even when a filter hides its pin or a saved move has another destination. The outlook covers the remaining 9 AM–5 PM hours today and the next five full local dates. It follows the current score settings. Browsing other dates or changing the planning window leaves this outlook unchanged.

Expand **Camp forecast** for two shortcuts. You can also choose **Rest of today** in a listed camp’s forecast or at a [private pin](#private-pins-and-verification-photos) with saved wind.

- **Today** counts full local daytime hours scoring 80 or higher. The hour underway stays visible in the grid with a white dot. The count starts at the next whole hour, or 9 AM before daytime begins. Tap the time to see the longest remaining stretch. Ties favor the earlier start. If none qualify, **See hours** opens the first full hour left. At 4 PM only the last hour is underway. At 5 PM this shortcut disappears until midnight.
- **Tonight** shows the largest gust forecast among hourly timestamps after 5 PM through 9 AM the next day. At night the label changes to **Until 9 AM** and uses the next whole hour through 9 AM. A new check for the coming night begins at 9 AM. Tap the forecast time to open the chart, even across midnight. If hours tie before rounding, the note gives the count and the link opens the earliest one. Times follow the camp’s clock. Repeated hours show their UTC offsets.

**2 AM forecast** identifies a point on the chart. Gusts can arrive earlier or later. A [check of the original forecasts](gust_timing.md) found that a fixed three-hour interpretation was inconsistent with the hourly values. The chart’s **Remaining hours** peak covers the rest of the local date, so it can differ from the overnight figure.

The grid uses teal for scores of 80 or higher, orange stripes for lower scores and dashes for past hours. A dip needs at least two adjacent scores below 80 on one date. The next calmer stretch needs at least two adjacent scores at 80 or above. These intervals include the current hour. A lone low reading in the current hour gets its own short note. Wind is the mean during the dip. Gusts show the highest forecast gust in that span.

Select a day to open the chart and hourly table at its first dip, otherwise its first isolated low score or the first available daytime hour. The chart follows that hour across a local midnight while it remains in the forecast. Closing it keeps your list, filters and saved decision. A stale, failed or incomplete outlook can hide this summary. It triggers no alerts, makes no new trip decisions and never checks a saved plan against new preference settings.

Take exact timing as an estimate. The [station experiment](spells.md) tested sustained wind above 9 mph separately from the app's personal wind and gust scores.

With the private build, run `node research/check_camp_hours.js --roster` to replay the time of receipt and every later whole hour before the 24-hour pause. It independently reads the speed and gust arrays and counts each location and each distinct model point. The two feature counts refer to receipt time only. The December 30, 2026 12 UTC run, received at 19:03:58 UTC, covered 62 locations on 51 points. Eight locations on six points had a two-hour stretch only by counting the current hour. Twenty locations on 17 points had a peak gust sample on the next date. These are overlapping forecasts, with no field verification. Counts will change with the issue. [Try the hours calculation in Python](learning.md#98-are-there-two-whole-hours-left).

Run `node research/check_camp_hours.js` with Playwright Core and Chromium for an offline simulation across four screen widths, including the second 1 AM at the fall clock change. `node research/check_field_pins.js` checks the same shortcuts on a synthetic private camp.

### Saved wind at your current camp

When comparisons pause, you can still reach **Wind check-in** beside your selected camp. To record an impression without seeing the forecast, use that button first. The wind log keeps the impression separate from any failed or old forecast. [How check-ins work](#wind-check-ins).

When the update failed or the last run is old, **Saved wind** opens the chart at the hour underway at that camp, even if filters hide the camp from the map. The button gives the local date, local hour and model age. The age starts at initialization, so a freshly downloaded forecast can already be many hours old. The chart keeps the date and **Reference only** beside the wind and gust values as you browse. These are earlier predictions. Actual conditions can differ.

The link appears only when the saved chart includes that exact UTC hour. It disappears if the hour is outside the displayed dates, the clock is suspect, copies conflict, a newer file supersedes this one or the forecast cannot be matched. At a repeated hour the UTC offset identifies which occurrence you are opening. The [Python example](learning.md#117-which-1-am-is-in-the-saved-forecast) shows why.

The shortcut makes no request. It cannot resume picks, check a saved move or replace your decision. Use **Forecast details** or **Menu → Forecast & updates** to retry. With usable wind, **Camp forecast** returns.

With a private build, Playwright Core and Chromium, run `node research/check_saved_hour.js` for offline browser checks. Add `--roster` to simulate a failed update using the file's full hourly series and compare each link with the original wind, gust, direction and camp clock through expiration.

### Daytime by hour

**Stay** means the comparison did not justify the proposed drive. You can still have a windy day. When a stay or watch has no daytime hours scoring 80 or higher across the entire window, the current camp card and saved banner turn amber. An access or forecast review takes precedence.

Open **Daytime by hour** to see the plan from 9 AM through 5 PM in each camp's local time. Each column starts on the indicated hour. Bold scores of 80 or higher count toward comfort. A score just below 80 displays as **<80** even if it would round up. The last column shows the longest continuous stretch at 80 or higher, with the earliest stretch winning a tie. A day with available hours but none at 80 opens the chart automatically and shows those hours in amber. These are preference scores based on forecast wind and gusts.

- A stay or watch shows the current camp on every date, including when you rule out a drive.
- A move shows the current camp for every date before departure and the destination from the drive date onward. The comparison cards cover only the dates from departure onward.
- With a setup time, dashes mark hours lost on the travel date. A 5 PM setup leaves no daytime hours on that date. With an unknown setup time, the starred row shows the full forecast before allowing for travel. The hours comparison still shows a range.

When local dates roll forward, an open preview can require **Compare again**. A stale forecast blocks a fresh preview. **View plan** shows the original hourly scores under the settings you saved. Follow the review status for changes since then. The length of the longest stretch adds context and has no effect on ranking, review or relocation tests.

### When no camp matches

**Watch this camp** keeps the current forecast for later review. A watch means the planner lacks a comparison. A **Stay** decision means the displayed alternative fell short or you ruled out that drive.

If a nearby match shares your forecast point, the preview explains why you can see another camp but have no separate wind forecast to compare. The planner skips camps on the same model point even when an incomplete series prevents the stronger hourly match on a card.

On the home screen, **See options** opens the planner when your current camp has no comparable free alternative. Under **Compare on the same dates**, each card changes one setting and shows the camp that would lead the new comparison. It can be farther away than another match. Check the fee, direct distance and coast. **Opposite coast** means a Gulf to Pacific comparison or the reverse. A larger radius can involve a much longer drive.

- **Try a larger radius** shows the smallest available increase with results, up to 300 km straight-line. Your price and beach filters stay in place.
- **Include other free camps** keeps the radius and drops the beach or fee evidence requirement if another free camp qualifies.
- **Include all camps** offers a broader search at the same radius. The counts separate free, paid and uncertain fees. Selecting this option can also include non-beach camps.

Each count represents eligible destinations with complete forecasts on the selected dates. Each must have a different forecast point from the current camp. Several destinations can share one forecast point. **Too little benefit to move** means no matching camp cleared the initial checks. **Wind gain** means the leading camp passed those checks. Review the actual road distance, setup, access and fees before deciding. If you entered drive details while editing, the card reflects those inputs for the same camp and departure. A veto remains visible when you return to that choice. Another drive can still be worth checking.

Direction, coast restriction and departure stay as selected. The optional checkbox under **More options** names the current coast or inland setting. See the [replay and limitations](offers.md). You must explicitly save the new comparison to replace a watch or plan.

### Compare departure dates

Suppose today is Tuesday and you want to camp somewhere Friday through Sunday. Select that range under **Later stays**. The planner assumes you stay here Wednesday and Thursday. It checks whether the drive on Friday would be worthwhile over the three selected dates. A day you spend here either way cannot make a move qualify. See the [weekend comparison](window_study.md).

To change the dates in the planner, use **Compare dates**. Changing the departure clears the trip estimates and can change the suggested destination. A stay always includes at least two dates at the destination. With at least three dates from tomorrow through the last day, open **Compare departure dates** to check the same alternative leaving tomorrow, one day later, and on the selected date if it starts later still. Each row covers the same overall period. Earlier dates count at the starting camp. A setup estimate applies to each trial in destination time. With setup unknown, ranges run from late to early arrival.

When waiting, the score cards and travel tests use the dates from departure through the fixed final date. The departure comparison includes all the shared days here. The running totals under the gain start on the drive date. The full distance and backtracking costs apply to each departure date. A stay or watch monitors the current site for the entire period. Saving a delayed move records which site is planned for each date. No automatic switch to a different date or destination occurs.

The current atlas reads earlier plans. For a move delayed by two to five days, the saved `wait` field records that count. Plans with no delay or a one-day delay still use the earlier boolean convention. Use the updated atlas to reopen a longer delay. Older builds can reject a history containing it. Keep the history and open the current build if that happens.

The optional [offline browser check](check_windows.js) needs a complete local atlas received within 17 hours of initialization, Playwright Core and Chromium. Run `node research/check_windows.js` from the project root. It uses fresh browser contexts and leaves your decisions alone.

### What justifies a move

These are provisional preferences. Scores use unrounded values and give each date equal weight. One comfortable daytime hour means an hourly score of at least 80 between 9 AM and 5 PM local time. Stay unless one alternative passes every test.

| Test | Requirement |
|---|---|
| Daytime comfort | Current mean below 80 and alternative mean at least 60 |
| Daytime gain | At least 15 points plus 0.05 points per km and 5 more for backtracking |
| General comfort | At least 10 points better on average |
| Comfortable daytime hours | At least one additional hour per day on average |
| Consistency | At least 10 Daytime points better on more than half the dates, with no date losing over 10 points |

For example, a camp 80 km away must improve Daytime by at least 19 points, or 24 if it involves backtracking. Backtracking means more than 0.1° of latitude opposite the selected travel direction. **Either way** removes that penalty. Rank passing camps by mean Daytime after subtracting distance and direction penalties. Ties at the nearest whole point favor free, then nearer camps, then stable IDs. Road distances can be much longer, especially between coasts. Check travel time, access, overnight permission and fees independently.

### Wind research

Choose **Outing times** to [compare three-hour starts](shared_margin.md). Select the earliest time you could head out, then compare the first time both forecasts allow with the calmest or last option. **Calmest in both runs** picks the start with the lowest peak across the two forecasts. **Calmest in day-of run** uses only the newer wind speeds to rank those same starts. Both break ties in favor of leaving earlier.

Each block represents one outing. Blocks are grouped by outcome. The counts of gains and losses compare the same date at the same station. A range shows how missing readings could affect the difference. Try **Todos Santos**, then **San Felipe**. To see the whole period again, choose **All stations and weeks**. This offline exercise uses sustained wind at stations and leaves your plan alone. [Standalone page](margin_view.html).

For **Dec 1–12**, open **Can a nearby station stand in?**. This uses November records and always checks the first shared start, regardless of the later start you chose above. A shorter bar means the source gave more accurate estimates of the chance of going over 9 mph. Choose **La Paz** at 9 AM to see how few outcomes were known. Try **Match the local start hour**, then choose **Noon**. We keep this section off the November view because those dates supplied the estimates. [What we learned about borrowing a station’s record](outing_transfer.md).

Choose **Station trips** to [compare the forecast with wind reports](gain_size.md). Change the forecast method, run or minimum gain. The diamond shows the forecast average for the drives that qualify. The station mark shows what the wind reports support. A mark to the left of zero means staying offered more light wind. A range accounts for missing readings. Expand **Would moving less often help?** to include stays and try a cost per drive. This historical test uses sustained wind alone and leaves your current settings unchanged.

Open **Better days** in [Station trips](gain_view.html) to [test the majority rule](better_days.md). Compare the same starts with the rule on and off. **Planner** keeps the other checks. **Hours only** keeps just the minimum gain after setup. Try **Monday**, **4 days**, then **Skip pair 2** under **Station sample** to see how one station pair affects the result. The figures come from historical wind reports. These controls leave saved trips and wind settings untouched.

Open **Arrival day** to compare [five-day station trips](first_afternoon.md). Start with **Monday** and **All four** station pairs. **Day one** adds the morning given up to the afternoon difference. Expand **What did the morning cost?** for the same drive with a 9 AM start at the destination. Try **Require 1+ extra hour that afternoon** to see which historical moves drop out and how much time that would gain or lose across all starts. The accuracy comparison holds the trips fixed across forecasts. None of these controls affect a saved trip.

Expand **Can another station stand in?** in **Arrival day** for the [station history comparison](borrow_wind.md). Choose a source of October observations. The comparison uses the selected run and region with its own fixed five-hour rule. It stays separate from the method and extra afternoon test above it. **Gained 5+ h** counts clear successes, **Lost time** counts moves finishing behind staying and **5 h uncertain** counts cases where missing readings could change whether the move cleared five hours. Individual measures can disagree. Compare **Speed error** with the result in hours per start.

Select **Move forecasts** to [check five-day gains](drive_retention.md) after noon setup. Compare planner picks with the largest initial gains, remove shared choices or restrict the comparison to similar starting gains. The striped part of each bar shows cards without a timely update. Expand the notes below to check whether a drive still passed every wind test. Morning updates can check daytime hours alone.

Open **Menu → Wind research** to explore [the autumn station comparison](daily_transfer.md) offline. Choose a region to see predictions made using only training stations at the other end of Baja. Switch the forecast run to compare the same dates from two starts. **Correct choices** counts days when a method picked the calmer of two stations. **Extra wind at chosen station** also accounts for how much windier a wrong choice was. **Hourly speed error** uses individual stations, including one without a nearby partner.

Select a row for the model inputs, gains and losses against the original forecast. On a phone, tap **Details** beneath the row. **Leave out one training station** shows how often the answer changed. Close the panel to return to the atlas. The comparison is separate from the map, preferences and saved decisions.

The atlas embeds each reviewed page separately. A missing or changed page leaves the others available. The menu item disappears if none are available. Forecasts still work. You can open [Station winds](transfer_view.html), [Move forecasts](retention_view.html) or [Station trips](gain_view.html) in a browser from a local checkout.

### Did the previous forecast agree?

When the current forecast favors a move, open **Review & save**. Look below the road and setup fields for the comparison with the previous forecast. If both runs support this drive, the summary gives the shorter one-way limit and, when timing matters, the earlier setup deadline. Expand it for each run’s limits, extra comfortable hours and Daytime gain. The lower table separates model start and retrieval times in UTC.

**Wind-based drive limit** is the longest one-way distance that clears the wind test in both forecasts. For example, if the two limits are 120 and 95 km, compare your road distance with 95 km. The actual route could be much shorter or longer. Both forecasts come from one model. In an [autumn station comparison](daily_order.md), the two runs chose the same station 79 times on days with enough readings. The other station was calmer 28 times. That comparison used daily wind speeds and forecasts 24 hours apart. It cannot tell you the odds for this camp.

**Comfortable only if you move** lists local times when both runs score the destination at least 80 and the starting camp below 80. The comparison matches the same local hour on each camp's clock. It shows only dates with matching hours. The first forecast can disagree with the decision overall even if some hours match.

Choose **Set up by** to remove hours you would miss at the destination. If you leave it blank, the list shows the earliest setup at 9 AM. The calculation below the list uses the current forecast, including gains that appear only in that forecast. Five hours gained and one lost by leaving give four net hours. The list is for unsaved drive previews with matching forecast dates and points. [Check the replay](shared_hours.md).

Leave **One-way road km** blank to see how the national road tests compare with that shorter limit. A warning below the shared limit can mean that even the broad road test is too long, the result depends on the surface or entrance, or a distance is uncertain. **At the limit** means the displayed distance equals the cutoff. Verify the actual distance. The expanded comparison uses road points within 1 km of each pin and reports when the 3 km test changes the conclusion. Look for the note on whether the totals include approaches.

The road note next to the distance field compares against the **current** run. The two-forecast panel uses the **shorter** limit. A drive can exceed the earlier limit alone. Enter your own road distance to replace the map comparison, or choose **Rule out this drive** if the approach is unsuitable. A map test never fills the distance field or vetoes a drive. [See the five-day replay](drive_maps.md).

Enter the expected road distance and the first full hour you can spend outside at the destination. **Earlier forecast** flags an estimate that only exceeds the previous limit. If the current run also falls short, the move preview gives way to a stay. If no travel time or distance could make the earlier forecast pass, the comparison explains the failed test and shows dashes for those limits. **Direct only** means the direct estimate fits but no permitted whole-kilometre road entry fits that run.

The check holds the departure date, destination, duration, direction, road estimate and score settings fixed. It uses all the move tests, including General comfort and consistency across dates. It asks whether this drive qualified even if another camp ranked higher. **Net hours** counts the difference in comfortable daytime hours over the trip. With **Set up by** blank, each range runs from late setup (5 PM or later) to early setup (9 AM or earlier). Select a time to exclude earlier hours at the destination on the travel date. **Any time** means every setup tested on that date clears the hours test. Check the actual drive and access separately. See the [joint travel comparison](agreement.md) for examples.

Both runs use the same model. Agreement gives context, with no change to ranking, alerts or the saved plan. The comparison is available only in a new move preview. If the immediately preceding 12-hour issue was never collected, failed validation, changed model points or lacks the same full dates, the line stays hidden. The offline build never fetches an earlier forecast. See the [December replay](repeat.md) for the limitations. With the matching private archive, Playwright Core and Chromium, run `node research/check_repeat.js` to test the preview offline.

A separate [five-day study](drive_update.md) compared two station forecasts issued 24 hours apart. Of 13 drives both supported, eight fell short on sustained wind alone. It used noon setup and a simpler rule. The atlas keeps the saved destination and its existing warning thresholds.

### Pan and zoom

Drag the main map to explore the area while a camp is selected. The **+** and **−** buttons keep the current view centered, even after you pan away from a highlighted camp or station. **Fit** returns to the search extent.

**Clear radius**, **Clear** above the mobile list and closing **Near a camp** remove the distance filter while keeping your map center and scale. The list and wind picks include all camps that match the remaining filters. The map can show more coastline when the search controls close. Choose **Fit** to see the full set of results. Choosing a new search center or radius still zooms to that search.

Double-click to zoom in around the pointer. Hold **Shift** and double-click to zoom out. Pinch on a trackpad or use two fingers on a touchscreen. The main map follows the midpoint between your fingers. Ordinary two-finger scrolling on a trackpad scrolls the page. On the smaller local road maps, double-click and trackpad pinch switch between the two available widths, centered on the pin.

Dragging on the map leaves its labels unselected. Click or tap a camp to see its details. The [offline interaction check](check_map_input.js) uses Playwright Core and Chromium with a locally built atlas.

### Resupply towns and dive centers

Open **Layers** beside **Near a camp**. Roads, resupply towns, dive centers and birding trips each have a switch. The amber town outlines start on. Hover over an outline or tap inside it to read the town name. The blue dive masks and green bird markers start off. A number groups nearby listings at the current scale. Select a group and choose a name to isolate its pin.

**Find a place** turns on the relevant layer and centers the map without changing the camp list, scores or saved plan. **Fit** returns to the current search. The town and dive switches also work on the 1 km and 4 km close-ups and stay in sync on the page. **Reset** restores the defaults.

The layers work offline. **View pin** opens an external map when online. The outlines cover selected localities with grocery leads. Check supplies and contact the dive operator to confirm its current meeting point. See [place sources and offline rebuilds](places.md).

### Private pins and verification photos

Select **Pins** in the map toolbar. Choose **Place on map** to tap a spot or drag the map beneath the crosshair, then select **Use this spot**. Or choose **Enter coordinates**. From a camp lead, **Add pin** starts at the center of the area. Adjust it to your actual location, especially near shore. Enter decimal latitude and negative longitude. The atlas does not request GPS access.

Name the camp. You can add setting, fee, cost, access and notes. **Auto** uses BC at or north of 28° N and BCS farther south for local forecast time. Choose a state explicitly near the boundary. **Save offline** keeps an unverified pin without making a network request. Open it from **Pins**, the purple map marker or **Layers → My pins** and **Find a place**. Use **Edit pin** to correct coordinates. Moving a camp clears its old wind, visit photo and verification. Deleting a pin removes its local record and weather copy.

Use **Wind check-in** on the camp pin to [record how it feels](#checking-in-at-a-private-pin). Past reports stay in the separate wind log when you edit or delete the pin.

**Save & get wind** or **Get wind** requests the selected point, rounded to 0.01° in each direction, from [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api). The provider sees the approximate location and connection details. Pin names, notes, photos and identifiers stay out of the request. Each pin has its own saved forecast. Open the pin and use **Update wind** when a new run is eligible. The normal atlas refresh only updates the catalog. The pin uses the same hourly checks, Daytime and General preferences, seven full local dates, gust display and freshness warnings as listed camps. Neighboring sites can share a forecast cell. Private pins stay out of wind rankings, travel recommendations and study data.

An open pin keeps the selected date, hour and **Wind** or **Comfort** view when the clock advances or a new forecast arrives. If the hour has passed, a current forecast opens at the first remaining hour. An old run shows **Saved hours** for reference. These clock checks make no network requests.

Tabs that share browser storage can pick up a wind download for the same pin. In browsers that support tab notifications, changing or deleting that camp in another tab returns the open forecast to **My pins**. Reopen the pin to check its position. [Follow the same hour across midnight in Python](learning.md#96-which-column-is-saturday).

Use **Verify camp** on a saved camp or **Verify stop** on a water marker. Choose a photo of the actual spot, confirm the visit date and optionally add notes. New verifications require a decodable photo. The atlas makes a JPEG copy up to 1,280 pixels on the long edge without the original file metadata. A satellite view cannot verify a visit. You are confirming the location yourself. The app does not authenticate what the photo depicts or establish overnight permission, availability or water quality.

A green check marks a verified water stop. The matching point keeps its date, photo and notes when the import order changes. Verified private camps use a purple check. Use **Photo & notes** or **Review photo** to update the record or **Undo verification** to remove its evidence. The camp or water point remains. An imported water stop that moves needs a fresh verification.

**Pins → Export backup** saves exact positions, visit dates, notes and photos in a private JSON file. Keep it out of the public repository. **Restore missing points** adds only missing records, checks photo data and leaves existing records alone. Download wind separately. The browser uses IndexedDB for field records and separate local storage for weather. Storage can change with the browser, profile or file location. If storage is unavailable, export before closing the tab. Nothing syncs to other devices automatically.

With a private build and Playwright Core, run `node research/check_field_pins.js`. The check creates temporary browser profiles, uses simulated weather and restores synthetic photos. [Try the circle rule in Python](learning.md#86-which-circles-still-need-a-pin).

### Comparing five days from a private pin

Open **Pins → your camp → Compare five days from this pin**. Assume you are staying at the pin tonight. Choose a listed camp to compare with staying put for the next five full dates, beginning tomorrow at the pin. The list includes eligible overnight camps in order of straight-line distance, independent of map filters. Check the fee, pin precision, access and actual drive separately.

**Set up by** means the first full hour you could spend outside at the other camp tomorrow, on its local clock. If you finish setting up at 12:20 PM, choose 1 PM. Leave **Unsure** for the range from losing all of the first day to being ready by 9 AM. Only the first day loses travel time. Staying keeps all five days.

Both columns count hours scoring at least 80 between 9 AM and 5 PM local time with your comfort settings. The second row counts days with at least two such hours in a row. A later arrival can leave you more total hours but fewer days with an outing. [Try this in Python](learning.md#115-does-a-later-arrival-cost-a-whole-outing).

The comparison runs offline. If the forecasts differ in age, update the older one with **Update wind** at the pin or **Menu → Forecast & updates** in the atlas. The two saved forecasts must come from the same usable run, cover the same five complete local dates and resolve to distinct forecast points. Around midnight a date may have started in only one state. Try again after both clocks pass midnight.

This is a manual comparison. It leaves the current camp, rankings and original plan alone. It does not check route feasibility, verify the pin or enter a trip in the log. Closing the pin clears the selection. The [last setup hour for extra time](#comparing-an-outing-with-staying) works here too. Road tests apply only between listed camps. The atlas never borrows another camp’s road distances for your pin.

For offline checks with a private build, Playwright Core and Chromium, run `node research/check_pin_compare.js`. Add `--roster` to replay each forecast location as a simulated origin against the eligible camps and check the counts against the hourly inputs at receipt.

### Unverified camp leads and water points

Open **Layers** and look under **Field stops**. Switch on **Camp leads** for orange tents or **Water points** for blue drops and green verification checks. Both start off. The same switches appear in local road views. Turning a layer on adds its entries to **Find a place**, grouped by the nearest mapped resupply town and straight-line distance when available. A town name gives you a reference even when the point lies well outside town.

The atlas hides a lead if any listed location or private camp lies within or on its reported radius. This includes short overnight stops, holds and pins hidden by filters. The test checks geographic overlap only. A listed site may have a different entrance or different access rules. Original numbers stay attached to their records. Moving or deleting the last private camp in an otherwise empty area brings the lead back.

Tap a numbered marker to choose an entry or **Zoom to group**. The number counts map entries. Each camp entry is itself a group of reported positions. Select one and zoom in to see its approximate radius in dashes. The center may be inaccessible or offshore. The outline shows the spread of reports and gives no indication of permission to camp. A water point gives no evidence of access, current supply or drinkability. Coordinates appear in latitude, longitude order.

These switches leave scored camps, nearby searches, guide stars and travel decisions alone. **Reset** switches both off. The references stay in the private atlas and work offline.

#### Area check

Choose an orange tent and open **Satellite** on the main map or a local road view. The square image includes the full reported circle, north arrow, 500 m scale and image width. Gray indicates missing data where noted. The image shows the 2021 landscape. Use **Place a camp pin** to record your actual spot. With no image supplement the same button on the map card reads **Area check**.

**Access note** in the finder or on the map card marks a report about a place inside the circle. Read the shaded note for what to check before driving in. The distance runs straight from the center to a park listing, locality marker or point on a mapped boundary. The vehicle entrance may be elsewhere. **Checked** gives the date we reviewed the sources. The stay or visit can be older. The note works offline. Expand **Sources** for links to open when connected. A missing note leaves access unresolved.

With the optional shoreline layer, **What’s upwind?** shows where the exact spot could matter. Switch between **First 1 km** and **Full 10 km**. A highlighted compass direction means that for wind **from** that direction, both maps show mostly water upwind of one sample spot and mostly land upwind of another. The same two spots must show the contrast on both maps. The 10 km view includes the first kilometre. A blank compass does not establish equal winds.

The center is a geographic reference. A caution appears when the two shorelines disagree at the center or both place it in water. The samples are hypothetical and say nothing about vehicle access or shelter. No wind request, comfort score or travel recommendation uses these positions. [Method](lead_area_design.md) · [Python exercise](learning.md#83-do-both-maps-agree-about-the-same-spots)

#### Rebuild the private layers

Use matching CSV and GeoJSON exports of unverified WGS84 points. From the repository root, substitute your own local paths.

```sh
python research/map_leads.py points.csv points.geojson
python research/sites.py
```

The [importer](map_leads.py) checks kind, status, coordinates and group statistics. It rejects duplicate entries and disagreements before replacing the local copy. The CSV has `kind,latitude,longitude,status,camp_positions,radius_km,span_km`. GeoJSON uses longitude then latitude with the remaining fields in properties. Use `unverified` throughout. For `camp_group` supply a count, radius and span. For `water` leave those three CSV fields blank and omit them in GeoJSON.

The private file `data/sites/map-leads.json` holds one copy of the records, source hashes and an integrity check. Later rebuilds use this file automatically. If it is absent or corrupt the atlas still works without the references. Keep the exports, local copy and generated HTML private.

To build the optional images use a Python environment with NumPy, Pillow and tifffile. Run `python research/camp_views.py --leads --fetch` to request missing public raster blocks from the [ESA WorldCover 2021 Sentinel-2 composite](https://registry.opendata.aws/esa-worldcover-vito-composites/). Omit `--fetch` for an offline rebuild from cached blocks. Then run `python research/sites.py`. The image builder reads only the imported areas. It needs a valid center and accepts up to 20% missing pixels on these wider views. The separate catalog image limit remains 4%. Rebuild `atlas-lead-views.json` after changing the area list or order. Unmatched imagery is skipped. The HTML includes the image credits and license.

Optional access notes live in `data/sites/lead-evidence.json`. Use a list of [report records](test_lead_evidence.py) with one per reviewed group. Use [lead_evidence.key](lead_evidence.py) on the complete group record and an independently sourced reference point in longitude, latitude order. Keep the source links, review date and limits of each report. The builder checks the full group identity and the reference distance. Reordering the export preserves the match. An invalid or unmatched record disables the note layer until reviewed. The builder never opens source links or adds these points to the forecast roster.

The listing check uses the current roster on every opening. To add the compass and generate a private field review, use the same offline environments and pinned source files as the [paired shoreline study](shore_pair.md#reproduce). The example uses a cached 00 UTC initialization. Supply an existing complete run matching your roster. Only the review of free beach alternatives needs the forecast grid.

```powershell
$python = "data/experiments/exposure-v1/env/Scripts/python.exe"
$env:PYTHONPATH = (Resolve-Path "data/roads/env/Lib/site-packages").Path
& $python research/lead_area.py data/roads/dec15 --issue 20261230_00 --save
& $python research/lead_area.py data/roads/dec15 --issue 20261230_00 --verify
python research/sites.py
```

The [script](lead_area.py) verifies the shoreline inputs and keeps the review and supporting records in `data/experiments/lead-area-v1`. Match the Markdown and JSON files by their shared filename. The review prioritizes areas without a listed pin by how many starting camps lack another free beach forecast within 100 km and can reach the circle by that straight-line measure. It cannot establish a drivable route or that an additional forecast point exists. Use the report only with the corresponding input order and atlas.

The private `atlas-lead-area.json` stores the map results. If group order, coordinates or group statistics change, rebuild the shoreline check. An incompatible layer is skipped without affecting the map pins. Run `python -S -m unittest discover -s research -p test_lead_area.py` for synthetic checks. With the private build, Node and Playwright Core, run `node research/check_map_leads.js` for offline interaction tests.

Shorelines from GSHHG 2.3.7 by Paul Wessel and Walter H. F. Smith, LGPL v3, and [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, via OpenStreetMap France.

### Birding and regional guide picks

Tap **★ Starred only** beside **Pins** on the main map. Smaller screens show **★ Starred**. The button turns gold and the map shows only starred camps within your search, centers in starred dive areas and starred birding trips. Stars reflect independent guide recommendations. The numbers on camps show wind rank.

If the current view contains no stars, the map suggests zooming out or tapping the button again. Turning the filter off restores your layers at the current center and zoom. The locations list, wind scores and saved plan stay unchanged.

In **Layers**, turn on **Birding trips** or choose a trip under **Find a place**. A green bird indicates the reference town. Open the marker for a short description, the provider and a link to confirm access, dates and meeting point. A town reference may be far from the actual outing.

Choose **★ Regional guide picks** in Layers or the map legend. Select a region and open any starred name to inspect the camp, dive area or birding trip. The source links show which guides recommended it. A star on a group includes a featured area. Zoom or open the group to see which one. An area's star makes no claim about a particular operator.

The guide covers the whole region even when your camp search is narrower. You can inspect a camp outside your current filters. Opening the guide leaves the saved plan, eligibility and wind scores alone. See the [counting rule and limitations](outings.md).

### Campsite images

Choose **See more → Campsite details**. The satellite ring marks the saved pin. On camps with a ground photo, expand **Satellite view of the pin** beneath the credit. Both image types work offline. The 2021 composite shows a historical landscape. Check the location notes and confirm access independently. External galleries require internet.

### Roads near a camp

Open **See more → Campsite details** to view the roads near a pin. In the drive comparison, expand **Local roads at both camps** under the access notes. Switch between **Start** and **Destination**. The controls change just this map. Entered road distance, setup time, browsing filters and the saved plan stay in place.

The **4 km** and **1 km** buttons set the width. North is up. The dashed ring marks an approximate area, and the pointed marker identifies a site pin. Neither locates a verified van entrance. The legend distinguishes paved, unpaved and unknown road surfaces from tracks. A track keeps its own symbol regardless of surface. Lines show selected OpenStreetMap features as of the date beneath the map. Confirm access and current conditions separately.

**Only tracks shown** or **No roads or tracks shown** describes what the offline map contains within 250 m of the pin. Zooming out leaves that distance unchanged. For an area pin, the entrance could be elsewhere. A road near the pin still needs an access check. See the [coverage audit](beach_change.md).

If a view has no roads, try the wider scale. Missing lines can result from incomplete mapping or filtering. If the [optional local layer](roads.md#local-maps) is missing or incompatible with this copy, campsite notes and the distance field remain available. The [pin sensitivity study](approaches.md) explains why the atlas keeps the original point.

### Access alerts

If a camp has an access alert, expand its row and select **Access notes**. When comparing drives, open the alert beside the road estimate to read the details without losing your entries. You can also see the warning on the alternative before widening a search. The alert stays visible after you supply a distance. A drive can pass the wind and distance tests while overnight parking remains uncertain.

The first alert covers [conflicting map references](entry.md). Confirm the vehicle entrance, where a van can stay overnight, and any booking requirement with the operator. If you cannot make the trip, select **Rule out this drive**. Only saving changes your decision.

A saved plan retains the alert and evidence available when issued. A new, changed or removed alert at a monitored camp prompts **Check access**. Review the current details alongside **When saved** where earlier notes exist. The original decision stays in place. Earlier snapshots without an alert field still work. Very early plans with no evidence snapshot cannot compare notes.

### A paid beach backup

Look for **Check access** on the top wind picks. In a drive comparison, open **View destination imagery** under the access notes to compare the dated view with the local roads. It appears only when the destination's identity, name, pin and precision match the current atlas. An older saved decision keeps its original evidence. Its images come from the current atlas.

If you cannot use the proposed route or parking spot, select **Rule out this drive**. When every qualifying free drive has been ruled out, **Compare a paid beach** may appear below the road fields. It shows the fee information, direct distance and any access alert. Confirm fees and permission before driving. The suggestion uses the same dates, direction, distance limit and wind tests. It appears only for a beach listed as paid.

Choosing the comparison changes **Free beach camps** to all beach fees, or **Free camps** to all camps, and opens that specific drive. Check its own road distance and setup time. Use **Back to free beach camps** or **Back to free camps** to restore the previous comparison. Each drive keeps its own entries while you compare the same departure. Changing the origin or starting over clears the drafts. Only saving replaces the active plan. See the [parking replay](parking.md) for a worked example.

### Check the road distance

**Drive may be too long** appears when all four national road estimates, including the approaches at both ends, exceed the distance justified by the Daytime gain. Compare the shortest estimate with the one-way limit on the home screen. Select **Check drive** to open that comparison. Enter the distance you expect to drive in **One-way road km**. An estimate exactly at the limit passes the distance check. A longer one favors staying. Setup time and overnight access still matter.

The amber card refers to the road to that particular camp. A neighboring camp may share its wind forecast and have a different entrance. **Check unpaved roads** or **Check entrances** means the estimates disagree. **Incomplete road data** means at least one estimate is unavailable or unmeasured. If only the 3 km search matched, check the gap between the mapped road and the pin. With no usable road layer at all, cards can lack a road label. See the [paired comparisons](card_roads.md).

The map never enters a distance, changes the rankings or selects a substitute. Saving with an unknown distance keeps it unknown. **Check saved drive** compares current road evidence at unchanged pins with the original wind limit. It does not trigger a forecast alert. A due review, a later wind warning, arrival and expired travel dates take priority.

Set **Current camp** and expand the camp you are considering. A dated road report appears when the two endpoints match a reviewed pair. Open it for the note, source links and the date the sources were last checked. You can read it offline even when the forecast favors staying. Opening a source requires a connection. Confirm the actual route and conditions locally. A report can be out of date, and a drive without one may never have been reviewed.

The same reports appear beside the relevant drive in **Review & save** and when checking an active saved move. They supply no route, distance or automatic veto. Changing a saved endpoint's location removes its old report from view. The notes stay out of saved plans and exports.

For a private build, the optional `data/sites/road-notes.json` contains a list of reports with `title`, `note`, `reported` and `checked` dates (YYYY-MM-DD), `sources` (one to four HTTPS URLs) and `ends`. Each of the two endpoint groups in `ends` contains one or more `[id, latitude, longitude]` entries matching the roster exactly. Only cross-group pairs are covered, in both directions. A changed pin, duplicate pair or malformed record disables the reports for that build. Review the [validator](road_notes.py) before adding records. Keep the file private.

When wind favors a move, look for a road caution beside the home preview. In **Review & save**, expand the note below **One-way road km**. **Road tests over wind limit** means even the broader national road test exceeds the cutoff at both pin radii. **Detour risk** means a broad network test is over the cutoff. **Map checks disagree** means the stricter OpenStreetMap test goes over but the optimistic one fits. Each alternative has its own check. A saved move with no estimate can show the comparison against its original cutoff under **Still worth the drive?**

**Check the crossing** applies to a Gulf–Pacific move when only the optimistic OpenStreetMap shortcut check found a link and that length fits the cutoff. The stricter check may miss a real road. The separate [national road comparison](#compare-road-surfaces) can add a more specific caution beside the home preview.

Both [map checks](shortcuts.md) are approximate. The optimistic one permits impossible shortcuts. The stricter one can miss roads. No caution can also mean the area has no comparable map data. Neither check supplies a road distance, changes wind order, triggers an alert or revises a saved decision. Enter your own one-way estimate to test the drive. The field shows how far over the cutoff you are when the estimate is too long.

**Wind favors** and **Drive to check** identify wind picks with travel details still to check. A passing move can say **Consider moving** once you have entered both road distance and setup time. Entering only a setup time leaves the distance unconfirmed.

The search radius and initial ranking use straight-line distances. When wind favors a move, **Daytime score cutoff** shows the longest whole-kilometre drive that still meets the Daytime gain requirement. For example, a 20-point gain with no backtracking covers 100 km. At 101 km the planner favors staying. The cutoff uses the unrounded scores. It says nothing about whether a road exists or how long the drive will take.

When a new move has no road estimate, the verdict shows the direct distance, the Daytime cutoff and whether the camps are on opposite coasts. Use **One-way road km** to enter an estimate in whole kilometres or leave it blank to keep the direct distance. The minimum entry is the rounded distance between the pins, at least 1 km. The penalty uses the larger of the entry and the unrounded direct distance. A trip can pass the distance test and still leave too few comfortable hours after setup.

For a 100 km cutoff, an estimate of 95 km leaves **5 km to spare**. At 100 km the drive still passes. At 101 km the extra kilometre costs the move. Try a longer distance under **Check before leaving** to see the effect without editing your saved plan. The [road comparison](road_margin.md) shows why the last few kilometres can matter.

Choose **Rule out this drive** to stay even if the distance is unknown. Neither a long drive nor ruling it out triggers a switch to a third camp. The departure rows use the same road details to compare dates.

**Save plan** keeps the road details with the decision and includes them in the private JSON export. Before the travel date, **Check before leaving** compares the saved distance with the latest cutoff for a saved move. The result leaves the original decision and alert rules alone. Plans saved without road details still use direct distance.

### Why a saved move falls short

Open a saved move and choose **Check before leaving**. If the updated forecast no longer justifies moving, the first reason appears under the result. Expand **Daily gains** to see any other reasons and compare **Saved** with **Latest** for the same dates. Neither opening the table nor testing a different arrival changes the plan.

**Stay** and **Move** show how each camp's score changed. Start with the highlighted date. A loss over 10 takes priority. Otherwise, if too few days qualify, the panel shows the previously qualifying day that fell furthest below +10. If only average scores fall short, compare the trip averages for the affected metric. Higher scores mean more comfortable conditions. The scores use your saved preferences. Scores and differences round separately.

For example, suppose staying improves from 65 to 72 and moving improves from 77 to 79. Both look better, but the advantage falls from +12 to +7. That day no longer counts toward the required majority. [See what happened on five-day drives](drive_changes.md). A road, arrival or hour shortfall by itself has no score comparison here.

Read each number as the Daytime score at the destination minus the score for staying, using that column's forecast. A change from **+12** to **−11** means the other camp used to look better on that date. It now looks worse by 11 points. For five days, at least three must gain 10 points or more. A single loss greater than 10 is enough to rule out the move. The planner checks unrounded values. **<+10.0** falls just short and **<−10.0** loses too much.

Dates before departure are excluded. Travel and setup affect the [hours left](#what-is-left-after-the-drive), while the daily points compare full dates at each camp. A same-forecast trial has no new wind to compare. A wind warning takes priority. Once the first travel date begins at either camp, use the [remaining hours](#check-before-leaving).

The [previous forecast](road_history.md) missed some changes and would also have interrupted people on drives that still qualified. There is no new automatic alert.

### Check the updated road limit

Open a saved move and choose **Check before leaving**. If you saved without a road distance and a newer forecast still favors the drive at direct distance, look for the one-way limit. A change like **120 → 95 km** means the new wind advantage justifies a shorter drive. Expand the note to see which estimates fit under **Saved** and **Latest**. Both columns use the same current map with the original pins.

**All four estimates now exceed the limit** means at least one estimate fit the saved forecast and none fit the new one. The wind can still favor moving in a straight line. **All four estimates now fit** means the new limit covers even the longest test. The map cannot verify entrances or road conditions. A mixed result names the [assumption to check](#check-the-drive-before-saving).

Choose **Enter road km** to try your own one-way distance. A saved or trial distance controls the comparison. Clear the trial to return to the saved inputs. A setup-only trial on the original forecast shows one column. A missing map leaves the direct check available. The planner skips this comparison if a wind warning needs attention, the move already falls short, or the travel date has begun at either camp.

The [forecast replay](road_followup.md) found that the 1 mph example would often have warned about drives that kept a fit. It stays optional. The map comparison never changes a plan or triggers a review.

### Check the drive before saving

If wind favors moving and **all four map estimates exceed the wind limit**, look below the comfortable hours and beside **Save plan**. The wind limit is the longest one-way drive the predicted Daytime gain justifies. The shortest of the four estimates includes both approaches and rounds up to whole kilometres. You may still need to meet a setup deadline.

Choose **Enter road km** to jump to the one-way distance field. Enter the distance between the actual entrances if you have it. Your entry controls the comparison. Clear it to see the map check again. If you save with the field blank, the planner keeps using direct distance. The map never supplies an entry or changes the saved choice. You can try another distance later under **Check before leaving**.

If some estimates fit and others exceed the limit, choose **Compare roads** beside **Save plan** to open the [road table](#compare-road-surfaces). The two numbers in a range are the smaller and larger estimates under the named rule. Exact equality fits.

* **Road surface matters** means the drive fits only in the tests allowing unpaved rural roads farther from camp. Check which roads you can use.
* **Check both entrances** means the drive fits only when the search for road points extends to 3 km around each pin. Confirm where the actual entrances are.
* **Check roads and entrances** means changing either assumption can change the result. The table identifies the combination that differs.

If any measurement is missing or all four estimates fit, neither save prompt appears. A quiet save area does not establish access. The tests share one road network and can miss a usable entrance or include an impassable stretch.

The [offline check](check_save_road.js) uses the private [approach study](road_gaps.md#scope-and-reproduction) archive and a matching atlas. Run `node research/check_save_road.js` with Playwright Core and Chromium. It repeats the original wind choices, tests both sides of each flagged distance limit and checks that saving and trying a different distance leave earlier plans intact.

### Compare road surfaces

For any proposed drive, leave **One-way road km** blank and expand the road note. The search radius uses direct distance. The drive can be longer by road and still pass the wind cutoff. **Road surface matters** means the predicted gain can cover the broader road distance but would fall short when unpaved rural roads are restricted. **Check the approaches** means a distance is missing in the tighter endpoint test.

The table compares whole kilometres against the Daytime cutoff. **Unpaved allowed** includes unpaved rural roads. **Near camps only** allows those links only when the whole link falls within 15 km of either camp. Both tests allow some streets with unknown surface. The 1 km and 3 km rows allow each end of the road section to fall within that radius of the pin.

With the [approach comparison](road_gaps.md), each test minimizes the sum of road distance and the two straight lines between road and pins. The totals round up to whole kilometres. **Fits** includes equality. **Over with gaps** means the road alone would fit. **Over before rounding** means even the road alone exceeds the limit by less than a kilometre. If a layer is missing or incompatible, the original road-only distances round down and the table explains that the approaches may be missing. Recheck actual access and distance in every case.

When the 1 km **Unpaved allowed** road section fits before adding the approaches, look for **Road surfaces** below the table. Compare total, marked unpaved and unknown kilometres. **Less unpaved** minimizes marked unpaved distance within the Daytime cutoff on roads alone. Check whether the unknown distance rises enough to offset the gain. Roads without a surface label could also be unpaved. A single surface description means the shortest test is already as good at the precision shown. **Drive unmeasured** means both pins matched one road point. Check the actual drive between entrances. [How the comparison works](surfaces.md).

**No pin match** means at least one endpoint lacks a road vertex. **No link** means both ends have candidates but the map found no connection between them. A verified entrance, actual road conditions and setup time still matter. Check those independently before deciding. The comparison omits turn restrictions. It provides no navigation or evidence of access.

The stricter test uses the 1 km row and the last column. Where the test omits both approaches its length can fall below the direct distance. Check the full distance separately. If the order of a free drive and its paid backup reverses with road surface at both pin radii, the offer shows their stricter test values. This note requires both drives to have known map results and no entered distance.

Changing the setup hour keeps the table open. Entering your own road distance or ruling out the drive hides the preview. The atlas never uses a map result to fill an estimate, select a different camp or change a saved trip. A saved move with no distance can show the current map against its original cutoff when the pins still match. The map results stay out of saved plans.

### Which entrance needs checking?

When the national road map has no matching road point within 1 km of a pin, the preview can flag the **start**, **destination** or **both entrances**. Open **Review & save** and choose **View start map** or **View destination map** at the warning. **Back to drive** returns to the comparison with your entries intact. On a saved move with the original pins, expand **Road tests** to inspect the affected end. Map buttons appear when both local maps are available.

**Both wider estimates fit** means the two road tests at a 3 km radius fit the one-way distance limit. Check the actual drive and setup hour separately. Even a short drive can leave too few comfortable hours. **No match within 3 km** leaves access unresolved. An approximate pin may mark a beach or a larger area. Check the actual entrance and local restrictions before relying on it.

The local OpenStreetMap view labels its full width. The national road tests measure a radius around each pin. The two sources can disagree. [See the comparison and its limits](road_ends.md).

**Offline build.** With the pinned [INEGI road package](rnc.md#sources-and-checks) and private roster, use the following commands after changes to eligible pins or coasts.

```text
python research/crossing_layer.py
python research/crossing_layer.py --verify
python research/crossing_layer.py --other
python research/surface_layer.py
python research/road_gaps_layer.py
python research/road_ends.py
python research/road_ends.py --verify
python research/sites.py
```

The first two commands rebuild and check opposite coasts. The third measures all remaining eligible pairs within 300 km and independently verifies them before updating the optional file. Use `--other --verify` to recheck that file alone. The fourth command compares the surface distances in both search directions before installing them. The fifth command checks all four approach scenarios against a second graph read in reverse before installing the private `atlas-road-gaps.json`. If either optional file is missing or inconsistent, the atlas skips that comparison. The builder checks the snapshot, roster, completeness and distance relationships. A missing or inconsistent file leaves the other pairs and earlier OpenStreetMap cautions usable. Read the [original crossing replay](crossing.md) and [beach comparison](reach.md). With matching local records, Playwright Core and Chromium run `node research/check_crossing.js`, `node research/check_parking.js` and `node research/check_road_gaps.js`.

The two `road_ends.py` commands compare the indexed roads with an independent scan and verify the private endpoint file. Missing or incompatible endpoint data leaves the general road warning in place. Run `node research/check_road_ends.js` to check the entrance links and the return to the drive.

### Check access at either end

In **Local roads at both camps**, open **Start access** or **Destination access** above the map. Leave it open and switch between **Start** and **Destination**. The name, notes, overnight reports, fees, review date and links follow the selected pin. Changing the map width keeps the notes open. If you came from an entrance warning, **Back to drive** returns to the same control.

**Current atlas** uses the evidence in the installed file, including later corrections. The date is the source review date. The original comparison retains its saved destination evidence. A change to either camp's name, coordinates or pin precision can make the old comparison's local maps unavailable. You can still inspect the current location in **Campsite details**. The notes work offline. Following an external source link requires a connection.

Before relying on an area pin, check the vehicle entrance, firm parking space and permission to stay. When both entrances are uncertain, resolving only one can leave the trip unmeasured. [See the paired checks](entrance_pairs.md).

### Compare another drive

When at least two camps pass the wind tests at their direct distances, open **Compare another drive** below the travel inputs. If a road estimate, veto or late setup favors staying, **See other drives** beside the decision opens the same list. You can always save the stay.

When the two qualifying camps share a forecast, open **Same forecast · Compare both drives**. The home preview calls the destination a **Drive to check**. A different camp can represent that same forecast among the three wind picks. Open **Menu → How picks work** for an explanation when the first pick is one of the two. Check both approaches. An area pin is approximate, and a shorter straight line can lead to a longer drive. Read the [overnight comparison](overnights.md) for an example.

The top row shows your selection. Compare the **gain over staying** with the minimum above the list. A range gives the late and early setup outcomes when the time is unknown. If the move depends on timing, the row shows the last qualifying setup hour in destination time. Each drive has its own road estimate, one-way Daytime cutoff, fee status and setup details. An overlong drive can still have positive hours. The distance test applies separately.

With road distance blank, each mapped drive shows two [national road checks](#compare-road-surfaces) for the 1 km pin radius. **Near camps only** limits unpaved rural roads to within 15 km of either camp. **Unpaved allowed** also considers those roads farther away. **Fits** means the map distance is within that drive's wind cutoff. Check setup time, actual roads and overnight permission separately.

If every drive exceeds its cutoff in the stricter test, a note appears above the rows. A missing or incomplete stricter measurement prevents this conclusion. **Partial distance** means the displayed map test would be shorter than the minimum distance between the pins. Select the drive to see the full table, including the wider endpoint test. Entering a distance, entering invalid text or ruling out a drive hides its map comparison. The other rows retain their own checks. See the [backup study](backup.md) for the limits of comparing alternatives.

For example, with three comfortable hours here and a two-day window, a move needs at least five comfortable hours after setup. One camp might offer eight before travel but only four after a 1 PM setup, a gain of one. A second camp with six hours before travel could retain five with setup by 10 AM, a gain of two. Check which arrival times are realistic. The [road study](road_choices.md) explains why the atlas leaves road estimates to you.

The count includes drives you already ruled out so you can revisit them. An invalid distance or a veto hides that row’s hour gain. Opposite-coast drives and camps sharing a forecast point with another qualifying destination carry notes. Access can differ even with the same modeled weather. Every destination must have a forecast point distinct from your current camp.

Choose a camp to see its access evidence, forecast and travel tests. Open **Full-day scores** to see the **Your selection** card. Switching back restores the distance, setup time and veto you entered for that drive. Changing your current camp, changing departure or starting a new comparison clears these drafts. If a filter change excludes your selection, restore the filter or choose **Return to ranked comparison**. No replacement is selected automatically.

Saving keeps the displayed comparison, including the alternative scores and only the displayed drive's travel details. Saved moves still check only the planned trip. A competitor improving never redirects you. [Try two hypothetical trips](learning.md#23-which-drive-is-worth-taking).

### What is left after the drive

**Leaving early?** appears in a new move preview with at least three days from the drive. Each row ends on the date shown and includes the travel day. It holds the two camps, departure, forecast and setup fixed. Reading the table leaves your dates, destination and saved decisions alone. Changing the main duration can select a different camp.

If setup is unknown, every row uses the same window as the forecast headline. A shorter stay may need an earlier setup. The gain counts forecast hours at 80+ after travel, compared with staying. The drive must also clear the full wind tests for that length. One extra day can raise the number of better days needed to make a majority.

An entered road distance applies to every length. Otherwise the wind tests use straight-line distance, with a separate check of map estimates against each stay's own distance limit. **Wind passes** cannot establish a drivable route. A blocked or rejected trip, unavailable comparison or saved record has no new table. [See the shorter stay study](short_stay.md).

**Forecast** labels an estimate. Expand the hours in a new comparison to see [how the cutoff affects the gain](score_margin.md). Each column counts hours reaching that score at both camps, removes the destination hours before setup, then subtracts the hours at home. Teal marks the 80+ calculation used for your trip. The other columns leave scores, settings and your decision unchanged. A looser cutoff can make moving less attractive if staying gains more hours.

With no setup time entered, each column uses the same setup window as the headline. A note gives a specific time when a different cutoff would put the gain below the required hours. The comparison uses the same time for both calculations. Saved decisions keep their original counts, with no new cutoff calculation attached.

In **Compare with staying** on a camp card or a private pin, open the cutoff line below the forecast. There the question is whether moving gains any time, even on a one-day outing. The separate move test requires more. Neither comparison estimates the odds of having the forecast weather.

When a drive qualifies on wind, select the comfortable hours line to compare **Stay** and **Move**. The comparison starts on the travel date. Both choices spend any earlier dates at your current camp.

If the move needs early setup and you haven't chosen a time, the headline counts only times **through the cutoff**. For example, **Moving adds 2–7 comfortable hours** with **By 2 PM** means at least two extra hours if you're ready then. The notice shows what happens one hour later. Enter your first full hour free at the destination to test that time.

Open **All setup times** by expanding the hours line. The details include late arrivals, so their low end can fall below the minimum or favor staying. **Original** always describes the saved forecast. Use **Check before leaving** to test updated conditions without changing it. [Example and checks](setup_range.md).

**Stretches** shows when you could spend time outside at each camp. Read across one date at a time. The eight bars run from 9 AM to 5 PM in each camp's local time. Teal hours reach 80 and gray hours fall below 80. Dashes mark time lost to travel or hours already underway or past during a departure check. The times above the bars show the longest uninterrupted run, with the earlier one winning a tie. Each heading counts dates with at least two consecutive hours at 80 or higher. The [two-hour example](stretches.md) leaves all scores and decision rules unchanged.

#### Days with time outside

Open **Why?** beside a stay or **Why stay?** in a trip preview. For a proposed drive, open the comfortable hours and choose **Stretches**. Expand **Days with time outside** to compare dates with at least two, three or four consecutive hours scoring 80+. A four-hour stretch also counts in the two shorter columns. Two shorter stretches separated by a windy hour stay separate. Compare each column with **Stay**. Green means more dates at the other camp and amber means fewer.

With unknown setup, the move rows show the earliest available start and later examples at noon, 3 PM and 5 PM on the first travel date. At 5 PM the destination has no daytime hours left that date. With setup specified, look for the single move row. During a departure check, hours already underway or past are excluded at each end. Times are local. The table cannot establish continuous calm between forecast samples.

The saved comparison uses the original wind and dates. **Check before leaving** keeps a trial or update separate. Changing setup or inspecting a table leaves the saved plan unchanged. A stay explanation is available before saving. This comparison adds no new condition to the move decision. [See the December replay](outing_days.md) or run `node research/check_travel_day.js` and `node research/check_departure.js` with the private atlas, Playwright Core and Chromium.

#### Does the same outing still fit?

For a saved move with a newer forecast, choose **Check before leaving** → **Time outside · Latest** → **Days with time outside**. Under **Starts at destination**, choose two, three or four hours. The default is three. The times on each row are possible *starts*. For example, 1–2 PM means either 1 PM or 2 PM. Every hour of the outing must score at least 80 and the outing must finish by 5 PM local time.

**Both** gives the earliest start the forecasts share. **Later** means the earliest saved start no longer works but a later one still does. **Shifted** means both columns offer times with no overlap. **Lost** means no time remains for that length. **New** marks a day that only the update offers.

Both columns apply the same setup and exclude elapsed hours. With setup unknown, the first day assumes the earliest remaining whole hour. A later arrival can remove options. Changing setup during the departure day keeps your selected outing length. A trial using only the saved forecast cannot show a wind update. Warnings take priority. This check never edits the plan or issues a move. [Read the forecast comparison](outing_update.md).

The two forecasts come from the same model. **Both** helps you find a time that still fits. It provides no independent wind measurement. In a [three-hour station check](shared_start.md), some shared starts had winds above the limit, especially with noon setup. Local exposure can differ even within one forecast cell.

**2h starts** lists every whole-hour start when both forecast hours score at least 80. If the stretch runs from 9 AM to 1 PM, **9–11 AM** means you can start at 9, 10 or 11 and finish by 1. Separate lines show separate stretches. **None** means two consecutive hours are unavailable. Wind can still vary within an hour, as the [station comparison](two_hours.md) illustrates.

Under **Check before leaving → Time outside · Latest → 2h starts**, look for **Saved** below a time. It shows where the earlier forecast offered different starts. Both forecasts use the same setup time and exclude any hour already underway. If the latest line says **None** above **Saved 3 PM**, the newer forecast has lost that last two-hour opportunity. Plans without saved hourly detail skip this comparison. [What happened when the times changed?](start_update.md)

With setup unknown the asterisk marks times assuming the earliest possible setup on the first date. A range such as **Move · 4–5 days** means later setup could cost a day. Enter the first full hour you expect to have free to see the revised options. A different stretch may become the longest.

**Totals** shows **Stay**, **Move** and **Gain** through each evening. A lasting lead starts on the first evening when moving is ahead and remains ahead at the end of every later day. A tie resets it.

#### Which hours change?

In **Stay or move?**, open the comfortable hours line and choose **Totals**. Under the running totals, look for **Which hours change?** A teal **+** marks an hour comfortable only if you move. An orange **−** marks one comfortable only if you stay, including time you would spend traveling or setting up. A dot means the same result at both camps. To see whether both camps are comfortable then, switch to **Stretches**.

Each column starts on the hour in each camp's local time. For example, 4 means 4 to 5 PM. Across time zones you are comparing the same part of your day. If setup is unknown and first-day hours depend on it, read either the 9 AM or the 5 PM row for that date. Count the remaining dates once. Enter **Set up by** to see just your scenario. Ten hours gained later and five lost to travel leave five extra hours. The table explains the existing recommendation. The [airport study](airport_turns.md) uses a separate speed threshold.

Saved comparisons keep the original hourly availability in the browser. Older plans without enough detail still show their running totals when available. Under **Check before leaving**, open **Time outside · Latest** for updated stretches and start times or **Time outside · Trial** when trying different travel details. On the departure date it uses only whole hours still ahead at each camp. A wind warning takes precedence over this extra view.

The recommendation above the hours includes wind, distance and direction tests. You might gain time but still see **Stay** because the road is too long. Ruling out a drive or entering an invalid distance hides its gain. Open **Full-day scores** for the Daytime and General scores and hours before driving. See the [historical comparison](lead_study.md) for how often the advantage started later in a stay.

**Wind favors** identifies a candidate using the full forecast. The atlas has no route times. Check its area or site pin, final approach, dated overnight evidence and fee notes in the comparison. The source check date records a review of published information. Neither the pin nor a report establishes current permission.

Leave **Set up by** at **Unknown** for the range of comfortable hours gained if ready by 9 AM versus 5 PM. The planner shows the latest whole hour that preserves the minimum gain. If the comparison still passes at 5 PM, the gain comes from the remaining days alone. Saving with the time unknown records the wind choice without asserting that the trip is feasible.

**Possible move** means you need to be ready by the displayed hour at the destination for the move to qualify. The cutoff appears above the travel inputs and beside the save button. A two-day visit needs at least two extra comfortable hours after travel. If waiting a day, count only the dates you would spend at the destination. The [worked example](learning.md#33-how-late-can-we-set-up) shows why an uncomfortable hour between two comfortable ones can matter for timing.

The saved banner labels the original cutoff. It stays tied to the original forecast. The atlas does not know whether you have departed. Check the drive, access and expected setup time separately. Earlier plans without hourly setup records get no inferred cutoff.

For a specific trip, select the first full hour you expect to have free at the destination on the travel date, using its local clock. Round setup at 11:30 AM up to noon. The planner assumes you spend the earlier daylight hours that day getting there. It removes only those destination hours that would have scored at least 80. The stay option keeps its whole window. Daytime and General still describe full days. The planner does not credit outdoor time before departure on the travel date or model an overnight journey.

If the remaining gain falls below the number of dates at the destination, the planner favors staying. It never applies one trip's arrival estimate to another alternative. Changing the leading camp, origin or date clears the time. Each new comparison starts without an arrival estimate. Only an explicit save replaces an existing plan.

### Station distances for a move

When the planner suggests a move, expand **What if the wind forecast is off?** below **Set up by**. The distances below the wind examples start at the two camp pins. **IFS point** is the forecast location used for the scores. **Station** is the nearest station in the atlas layer as of the UTC check shown. An area pin may be some distance from where you park.

**Same station for both camps** means there is only one reference to consult. It cannot tell which was calmer. Two stations can also use a single forecast point. Even a nearby station may be on the other side of a ridge or bay. Open **Nearest station** in the individual camp details to check the report time and find it on the map.

**Report age** counts whole hours since the station observed wind. At 24 hours the label changes to **Archived**. The atlas checks the device clock each minute and when you return to the tab. A clock behind the layer check can make the comparison unavailable.

**Report times** shows how far apart the two latest observations were. Open it to see which station reported earlier, both observation and receipt times and when the layer was checked. All times inside are UTC. Gaps under six minutes include seconds when needed. Longer gaps round to the nearest minute. A shared station has one age and no gap. Even simultaneous reports can come from [very different locations](station_pairs.md).

**Menu → Wind stations** shows how many reports in the full layer are archived. On desktop, hover over a station cross for its age. Refreshing the forecast in the browser leaves the station layer in the file unchanged. Open a newly built copy to see newer reports when available. [See how long an offline copy stays recent](station_age.md).

On a saved move or travel trial the station row still uses this atlas's dated layer. The row is omitted if a pin changed or a station link cannot be verified. Matching the station and camp forecast points requires the same forecast issue, with both camp points unchanged. A newer browser forecast can therefore leave the station distances available without a point comparison. Reports can have [gaps even after a successful download](station_delay.md). They never change a saved choice or its alerts.

### What if the wind is off by 2 mph?

Open **What if the wind forecast is off?** below **Set up by** when the planner favors moving. Read **Move − stay** as the extra comfortable daytime hours you would gain after travel. A negative value means staying gives you more time. If setup is unknown, the range runs from 5 PM to 9 AM setup, with the lower gain first.

**By 1 PM** means the drive still passes that row’s tests if you are ready at 1 PM local time at the destination. Later setup loses too many hours. **Needed by 1 PM** means your selected time is already too late for that example. If another test rules out moving at any hour, the row explains why. If all rows can pass, the summary gives the earliest of their deadlines when one matters.

If the hours look good but the move still falls short, look at **Move test**. The Daytime score must improve by 15 points plus one point per 20 km. Backtracking adds five more points. The planner uses unrounded scores.

* **Daytime gain under 15** means even a very short drive would fall short. **Too far even in a straight line** means the gain clears the fixed minimum but cannot cover the distance between the pins.
* **Drive too long** with **60 km max** means that example allows a one-way drive of up to 60 km. If a setup deadline appears too, both limits apply. Check the actual distance between entrances. The limit says nothing about which roads exist or are open.
* **Too far and setup too late** means a shorter drive alone cannot help at the chosen time. If another test also fails, the row names it. **No whole km fits** means even the shortest whole-kilometre entry exceeds the limit.

The optional `windDistance` details stay with each new saved move. Older plans can still show **Daytime gain too small**. Changing a trial leaves the original limits and review time alone. [See the distance replay](wind_distance.md).

In a new comparison without a road entry, **Direct test** describes the straight-line result. When a row qualifies at that distance, a map note can show how its own wind limit compares with the four estimates. **All four over** means every estimate exceeds that row’s one-way limit. Mixed results name the assumption to check. If all four fit or the layer is unavailable, the row has no map note. Setup time still matters. These extra limits apply only to the live preview. [See the five-day replay](road_sensitivity.md).

After a road entry, a shorter-drive limit can show **Over on map**, **Within on map**, a [mixed result](#check-the-drive-before-saving) or **Map incomplete**. The first two labels require all four [national road tests](#compare-road-surfaces) to agree for that wind example. An unmatched end, missing connection or unmeasured distance prevents that claim. The atlas uses the current map only while the original pins still match. These labels never replace your entry, prove a route exists or change a saved decision.

Saved plans keep the original examples. A [trial before leaving](#checking-a-saved-forecast) uses its own setup and wind information. Older examples without the supporting hours can still say **Depends on arrival**. The atlas never fills in an original deadline from a newer forecast. [See the wind and setup replay](setup_wind.md).

The first row uses the forecast. Each example starts from that same forecast.

* **2 mph calmer here** subtracts 2 mph from each hourly wind speed and gust at your current camp, with a minimum of zero. The destination keeps its forecast.
* **2 mph windier there** adds 2 mph to each hourly wind speed and gust at the destination. Your current camp keeps its forecast.
* **1 mph calmer here, 1 mph windier there** changes both camps together. An hour here might become comfortable just as another hour there drops below 80. That can erase the gain even if the move still passes both separate tests. The [station replay](split_wind.md) shows why the examples stay advisory.

The atlas converts km/h to mph before making these changes. It recalculates Daytime, General and comfortable hours from the travel date through the last date, including night winds in General. A later start leaves all earlier dates out of the difference. The same settings, distance, backtracking penalty and setup assumption apply throughout. A row shows the first failed requirement. Even a gain of several hours can come with too small a Daytime improvement to justify the distance.

We chose 2 mph to illustrate sensitivity. Actual errors can differ by hour, affect both camps together or be much larger. The distances to model points describe the grid geometry. Neither the distances nor the examples give the odds of a forecast error. The examples never change the ranking, issue an alert or replace a decision.

New saved moves keep the original rows locally in an optional `windTest` field, included in private exports. Older plans keep the examples they had when saved. A missing or malformed example leaves the plan usable. **Check before leaving** can show a separate table for a newer forecast when all travel dates are still complete, the move still qualifies for at least one allowed setup time and there is no wind warning. The new rows use the saved preferences and stay out of decision history.

### Testing a saved drive

Open **View plan → Still worth the drive?** before the travel date begins at either camp. Enter **One-way road km**, choose **Set up by** in destination time, or try both. Each blank keeps the saved value. If the plan had no estimates, the defaults are the direct distance and a range of possible setup times.

Choose **Test estimates**. The **Saved** column preserves the original forecast and travel details. **Trial** uses your estimates with the forecast in the open atlas. Both use the same camps, dates, direction and comfort preferences. A positive **Move minus stay** can still fall short of the Daytime gain required for a long drive.

If the atlas has a newer forecast, read **Travel changes alone**, **Forecast update alone** and **Both changes** together. For example, a 115 km drive can pass an original cutoff of 135 km. A shorter direct trip can also pass an updated cutoff of 100 km. Combining the estimate and update puts the drive 15 km over the cutoff. See the [autumn replay](trip_trial.md) for more examples.

**Clear estimates** or close the plan to discard the trial. It never replaces the saved move, adds a history entry, selects another destination or changes monitoring. Warnings and missing or conflicting information take priority. Once either camp reaches the travel date, road trials end. You can still try a setup time in the remaining hours check.

### Check before leaving

**On travel day, start on the home screen.** Look under the saved destination for the remaining comfortable hours. Tap that estimate to open the detailed check. If it says **Set up by noon**, you need to be ready to spend time outside at noon on the destination clock. Arriving at 12:01 leaves 1 PM as the first possible full hour. With a saved setup time the estimate uses that time. Without one it checks the range of times still possible.

**Hours only** counts the advantage over staying through the end of the plan. The drive, access and full-day scores still matter. If the [morning comparison](#morning-daytime-check) fell short, the home screen can flag it even when moving offers enough hours. See the [five travel-day checks](home_hours.md). A wind warning, a change of access, an unavailable update or a closed travel window can replace the estimate with a review message. If you've arrived, set the destination as your current camp to stop seeing the drive comparison. The top wind picks remain available for browsing when weather is current. They never replace the saved decision.

While you are still at the starting camp, open **View plan** on a saved move. Leave any trial fields blank and choose **Check before leaving**. Use **Review plan** if the atlas shows a wind warning. The check runs locally with the active forecast. [Update wind](#updating-wind-on-the-road) or reload a newer file in the same browser.

The table compares **Saved** and **Latest** for the same two camps. **Move minus stay** is the difference in comfortable daytime hours after accounting for travel. A negative number favors staying. Both columns start with the saved setup hour, or a range from late to early setup when the time was unknown. For a delayed departure the check excludes all dates spent at the starting camp before departure.

**5 PM or later** means you get no usable daytime hours at the destination on the travel date. If that is the cutoff, later dates alone supply enough hours. **Falls short** means no setup hour passes the available tests. A wind warning takes priority and hides the cutoff and setup choices.

- **Before the travel date**, the check repeats the wind and travel tests using the original comfort preferences, distance cost and direction. If the saved time was unknown and timing matters, **Set up by** shows the last qualifying whole hour. The check never ranks a third campsite. See the [worked example](learning.md#7-is-the-saved-trip-still-worth-it).
- **Once the travel date begins at either camp**, look for **Comfortable hours left**. With a newer forecast, use **Set up by** to try the first whole hour you expect to be free at the destination, in local time. Open **Compare forecasts** to see both estimates for that time and the last qualifying hour for each. Elapsed hours and the hour in progress no longer count, even in the saved column. If only 5 PM remains, the atlas shows the result directly.
- **Read the setup cutoff as an hours estimate.** The minimum is still one extra comfortable hour per destination date on average. In [one example](departure_study.md), moving gained three hours at noon and none at 3 PM. The [morning check](#morning-daytime-check) can also tell you whether the Daytime gain justifies the distance. If the result expires, choose **Check again**. Trying an estimate never extends the original deadline. The check closes after the saved setup hour or at 5 PM at either camp, whichever comes first.
- **If access or weather data are in doubt**, the atlas can hide the button or explain why no result is available. The comparison requires both original model points, matching forecast hours and unchanged site details. An older plan that lacks access or first-day information requires a new comparison. A newer file with the same initialization as the original forecast cannot show an update.

A check never dismisses a wind warning or changes the saved decision. Expand **Original comparison** to see the original evidence and options. Choose **New comparison** to start over. Only **Replace saved plan** adopts a new decision.

The optional [departure check](check_departure.js) uses synthetic forecasts in fresh, offline browser contexts. Run `node research/check_departure.js` with a local atlas, Playwright Core and Chromium available.

#### Which extra hours survived?

On a saved move, select **Check before leaving → Time outside → Gains** after an update. Use **Set up by** to try a different time. Before the travel date press **Check before leaving** again after editing. On the travel date the grid updates as you choose. The original plan stays unchanged.

Read across each local day from 9 AM to 5 PM. A **+** means only moving offers a comfortable hour. A **−** means only staying does. A dot means neither option has an advantage. Outlines mark changes since the saved forecast, using the same setup time and excluding elapsed hours at each camp. Two first-day rows are alternative setup times. Read one of them and count the later days once.

The heading gives the net difference after subtracting losses. The line below counts original extra hours that still favor moving and any new ones. If missing the longest run of plus signs on one date would take the gain below the minimum, the note shows when that stretch occurs. This is a what-if check. It leaves other hours fixed and gives no odds of a reversal. A trial using only the original forecast shows the balance without claiming a forecast change.

**Select an hour** by tapping a cell, or tab into the grid and use the arrow keys. The panel under the grid gives the local hour and each option’s current score, wind and gust in mph. A dot can mean both camps are comfortable or neither is. The saved comfort settings apply even if you changed your preferences later. A score just under 80 displays as `<80` if it would otherwise round up. The winds shown to one decimal place can also be rounded.

On an updated forecast, the panel shows which option the saved forecast favored when that differed. The original hourly comparison records whether each camp reached 80. The displayed wind values come from the active forecast. Unavailable hours are marked as past, underway or lost to setup. Changing the setup time or rechecking clears the selection. [Compare paired station observations](gain_evidence.md).

Wind warnings take priority. The grid also stays hidden if the original plan lacks the individual hours for a comparison. [See what changed in December](gain_hours.md).

### Morning Daytime check

Open **View plan → Check before leaving** on the travel date with a newer forecast. If neither camp has passed 9 AM local time, look above **Set up by** for **Daytime checks still pass** or **Daytime falls short**. Check early when crossing a time zone. Once either camp has started using its first daytime hour, the atlas compares the whole hours left.

**After 9 AM**, tap the estimate under the saved destination. Expand **9 AM replay** for the scores and the reason a drive fell short. This shows what the current forecast said at the first local 9 AM, even if you first opened it later. The panel shows both clocks when they differ. The forecast must have arrived by that cutoff. If a later update replaces it, the atlas explains why it can only compare [the hours left](daytime_replay.md). It never adds a past hour back into the estimate.

The Daytime scores cover 9 AM to 5 PM on each destination date, before allowing for travel. The required gain uses your saved distance and any backtracking penalty. The check also looks for enough days with a clear improvement and flags a loss over ten points on any day. Changing the setup hour in destination time changes the available hours while leaving these scores alone.

In [one morning update](daybreak.md), moving still offered eight extra hours after noon setup. The average gain fell just short for the distance and one day lost nearly 13 points. General needs the whole night, so a morning update cannot repeat the full comparison. The saved plan stays in place. A wind warning takes priority.

### Why the gain changed

On the travel date, use **Check before leaving → Compare forecasts** with an updated forecast. **How the gain changed** explains the difference in comfortable hours for moving minus staying. A positive change favors moving in this one calculation. The saved plan, warnings and driving assumptions stay in place.

- **Time passed** removes hours that have already begun. At a fixed setup time still ahead, those hours could only count for staying. The advantage of moving can grow even if the forecast stays exactly the same.
- **Wind update** compares the same remaining hours under the two forecasts. The wind at either camp can change the gain.

Select **Set up by** for one comparison, in destination time. The original gain shown here uses that same setup in the saved forecast, even if you saved a different estimate. **Unknown** shows the range of wind effects across all remaining setup choices. The largest effect can occur between the earliest and latest setup.

**Received** uses the starting camp's clock and identifies when the forecast inputs arrived. A file can reach your travel device later. The IFS run time is in UTC. In the [December example](morning.md), the gain held at seven hours because the effects canceled.

### After a move

When you reach the destination, open **View plan** and select **Set as current camp** beside its name. You can also use the current camp selector above the map. **At saved destination** replaces the drive advice once the identifier, state and coordinates match the saved destination. The atlas uses your selection. It has no GPS track, arrival time or record of the drive.

Open **Camp forecast** on the home screen or **View camp forecast** in the saved plan to see conditions where you are. The latter opens today's chart without clearing the map search. **Original comparison** keeps the original camps, dates, estimates and scores. **Compare from here** starts a fresh comparison with this camp as the origin, retaining the saved duration and search settings. Review the dates and enter any new trip estimates. Only **Replace saved plan** records another decision.

**If you get there early**, read the camp name on each warning. The saved wind checks still follow the original dates and setup hour. For a delayed move they can still flag the starting camp. Worsening wind, access changes, a forecast outage and the scheduled review still take priority.

Choosing another camp also hides the old drive check. A shared weather point, nearby pin or changed coordinates cannot establish a match. Selecting the starting camp again or clearing **Current camp** restores the original drive check when its travel window and forecast still allow it. A second tab sharing browser storage picks up the change.

With a complete private build, Node, Playwright Core and Chromium, run `node research/check_arrival.js` for the [offline scenarios](check_arrival.js). Add `--roster` to replay the current forecast at its actual receipt across all eligible origins, 21 stay windows, three directions and three fee scopes at 100 km. Each move is checked at the starting camp, destination and a third site. Counts depend on the local issue and roster. The [Python example](learning.md#87-are-we-at-the-saved-destination) illustrates the location check.

### Wind before saved checks

After you select the destination, the home card shows when wind checks there begin. Tap **Before checks** for the hour with the highest forecast gust from the current hour up to that start time. Open **View plan** for the first two consecutive hourly scores below 80. Tap the time to jump to the first of those hours, even if the second is after midnight. The forecast opens without changing your map search. When a warning takes priority, look in **Review plan**.

All times are local to the destination. If you entered a setup hour, checks there start then. Otherwise they begin at 9 AM for a delayed move or midnight for a move on the first planned date. The earlier view includes the hour in progress and ends just before that first check. It disappears when the checks begin. Gust times mark forecast samples. Ties open the earliest sample.

The earlier view uses your current comfort settings and requires a complete, usable forecast. An unavailable forecast leaves no peak to open. A single low hour can still matter even when there is no consecutive pair. These hours do not change the saved settings, comparison, review date or alerts. See the [December replay](early_wind.md) for an example of what the longer view adds.

### Reading a saved plan offline

If an update fails, choose **Review plan**. The summary shows the original local dates and the model issue used for the last check. The issue time can precede the download by several hours.

- **Saved move** shows both camps. For a later stay, the starting camp gets every date before departure. The destination gets the remaining dates. A saved road estimate and setup time describe the proposed trip. The atlas has no record of whether you drove.
- **Saved stay** keeps the whole window at the starting camp, including when you ruled out a drive. **Saved watch** means there was no suitable comparison.
- **Notes** opens the camp's record in this copy of the atlas. If the record is missing, the stored name remains visible. Open **Original comparison** for the earlier forecast, hourly scores and any access evidence included with that comparison.

Wind warnings and access changes appear above the summary. **Forecast details** opens the [forecast timing and recovery instructions](#checking-a-saved-forecast) when new comparisons are paused. Browser updates apply immediately. After a computer refresh, reload the same file in the same browser. A newer issue can prompt a review. It cannot choose a new destination for you.

The summary also appears during a review with a usable forecast, or after the saved travel window closes. The drive check ends after your planned setup time or at 5 PM on the travel date at either camp, whichever comes first. It also disappears when your current camp differs from the saved starting pin. The atlas still checks the planned camp through the review period. Only a new save changes the plan.

### When to review

Reload the atlas after the forecast file refreshes. The scheduler attempts to update the file. An open tab cannot see a newer file until you reload it. Review messages appear in the atlas only. The normal review is at 5 PM local time at the planned camp on the last date. Use **View plan** or **Review plan** to inspect the original comparison, then **New comparison** to consider a change when forecasts are available.

Each newer model cycle checks the camp planned for each date. It uses the original score settings and compares the same remaining hours against the forecast saved at issue, including the current hour and stopping at review time. This captures gradual deterioration. The atlas flags **Review now** if either condition occurs.

- On any one date with at least three daytime hours left, the remaining Daytime mean falls by at least 20 points to below 60.
- Two consecutive hours, day or night, each fall by at least 30 points to below 40.

An early review stays flagged until the regular review or a replacement. A better competitor never triggers a review. No check automatically substitutes a different camp. For a move with a setup time, destination monitoring begins at that hour. A delayed move checks the saved starting camp through 11 PM on the last date before departure, then the destination from setup or 9 AM local time if unknown. The intervening travel period is unmonitored. A streak of worsening hours cannot span different camps. Missing matching hours, conflicting comfort scores for the same model run, older runs, a changed model point or a failed or stale forecast pause verification.

Changes to the planned pin, precision, coast, eligibility, fee status, applicable beach restriction or saved access, fee or overnight notes prompt an access check. Delayed moves and comparisons with an arrival time or road details watch both endpoints, including when travel led to staying. **Check before leaving** always checks both camps. Updating only a source link or check date leaves the plan in place.

Open **Review plan** to see each affected camp. **When saved** reveals the previous wording under a changed note. **Current campsite details** opens the updated record when available. Expand **Original comparison** to inspect the earlier decision. Older plans show only the evidence originally recorded.

While access is under review, the atlas keeps checking the original wind forecast against newer runs at the same locations. A wind decline and an access change can appear together under **Check access**. A moved pin or missing record pauses that comparison. Existing wind warnings remain visible. The atlas withholds a fresh drive assessment until you resolve access in a new comparison. Only an explicit save replaces a plan.

### Reading a wind warning

Open **Review plan** to see when the change affects the planned camp. The first warning stays visible even if a later forecast improves. The interval uses the camp's local clock and can cross midnight. If the clock changes during the interval, the atlas shows the GMT offsets. A delayed move can trigger a warning at the starting camp before you leave.

- **Saved** gives the original hourly scores. **Alert** gives the scores from the first run that prompted review. The mean change above the table refers to these two columns. A daytime warning includes the applicable hours through 5 PM, beginning with the hour in progress if the day has started and skipping time before a known setup. The overnight test can also apply during the day.
- **Latest** appears when the file contains a usable newer forecast. Wind and gusts in mph come from the forecast in this file, using the same grid point. Scores use the original preferences. Wind speeds cannot be reconstructed from the saved scores alone.
- If the entire interval is still available, the atlas checks the same test against the original scores for those hours. Another part of the stay could still be windy. Dashes mark elapsed hours and a partial window gets no new verdict. The current hour counts until it ends.

**Also worth reviewing** appears above the first warning when the open forecast meets a review test for at least one additional hour. This check looks through the remaining plan, even after the first warning has passed. If a wind spell continues into the next hour, the two windows can overlap. A delayed move can also put the second window at a different camp. Open **Hourly wind and scores** for the saved and latest scores, wind and gusts at the indicated camp in local time. The warning at the top of the home screen stays tied to the first change.

The atlas shows one additional window. It scans dates in order, checking consecutive pairs before the daytime average for each date. The same saved settings and setup exclusions apply. A day with fewer than three daytime hours left still qualifies for the two-hour test. **No additional hours meet the review tests** describes the change from the saved forecast. Wind could already have been strong when you saved it. A paused check leaves that question open. See the [autumn example](warning_study.md) for a shift from 2–4 AM to 4–6 AM.

The original warning stays visible if the data expire, a location changes, a saved score conflicts with a copy of the alert run, or the next forecast is incomplete. In those cases the atlas withholds the new readings. A plan missing the detailed warning record retains its summary. Reviewing the table neither dismisses the warning nor writes a new decision. The last checked cycle on a flagged plan remains the one that raised the warning. The table identifies any newer forecast separately.

### Private decision history

The browser keeps up to 30 decisions locally. Only the newest is active. **Export decisions** downloads a private JSON file with the comparison, site identifiers and pins, evidence, setup assumption, exclusion reasons, scoring preferences, issue and forecast times, original hourly scores, last checked cycle and scores, and any deterioration flag. When checking a newer run for a move, the atlas also stores the two camps' hourly scores for that issue in `checkedRoute` to detect conflicting copies. Using **Check before leaving** adds no history record.

Keep exports outside Git. These are decisions, with no evidence of where anyone slept or how comfortable it was. **Clear saved plans** requires a second click and clears the history in that browser. When storage is unavailable the plan survives only in the open tab. Use the same browser and file path to reopen saved plans.

## Seven-day wind outlook

Run `python research/sites.py --refresh` to update the forecast, station overlay and local files. The owner's six-hour job tries this after each station collection, even when the station command fails. The first build downloads [Natural Earth](https://www.naturalearthdata.com/) boundaries. Run `python research/sites.py` without the flag for a cached rebuild after that. Changing the set of weather coordinates requires a new download.

Open or reload `data/sites/index.html` in a browser. The map, forecasts and details work offline. External references and map links need internet access. The companion `campsites.geojson` uses longitude then latitude and includes the nearest recent station by great-circle distance at build time. The archive collector never reads the site list.

- **Timing.** The atlas requests the latest 00 or 12 UTC [ECMWF IFS run](https://open-meteo.com/en/docs/single-runs-api) at least six hours old. The shorter cycles cannot cover the whole week. The 216 hourly values start at initialization, allowing time for publication and local calendar boundaries. Open **Menu** and select the forecast age for the run and download times in UTC.
- **Comparison.** Select any day in the wind panel. The expanded week shows the mean 10 m speed and highest gust value among the eight hourly samples from 9 AM through 4 PM in each site's time zone. The separate button for today includes every hour from the current hour through 11 PM. BC uses America/Tijuana and BCS uses America/Mazatlan. Local dates may differ around midnight. Speeds are in mph. The hourly table gives wind direction as the bearing it comes from. Forecasts leave access flags unchanged.
- **Resolution.** The [gust interval](gust_timing.md) is uncertain. The [IFS provider](https://open-meteo.com/en/docs/ecmwf-api) interpolates the hourly timeline from coarser steps beyond hour 90. The atlas displays the distance to the chosen land grid point and flags shared grid points. A 9 km forecast can miss wind shelter at individual sites. The station overlay is for context only.
- **Recovery.** The private `data/sites/forecasts` folder holds compressed responses, request URLs, timestamps and SHA-256 checksums. Repeated calls reuse valid snapshots. A failed refresh returns a nonzero exit code and shows a warning with the last valid matching snapshot. Without a matching snapshot the failed refresh leaves the previous atlas in place. At 24 hours after initialization, the page flags the saved outlook and preserves the original dates. Reload after the next successful refresh to see new values.

Private downloads, site coordinates, the map, SQLite files and future trip logs stay outside Git. Only the generic tools, methods and previously published aggregate pilot results are tracked.

### Comparing daytime hours

Open a listed camp’s **Wind outlook**, choose a date and expand **Compare forecasts** above the chart. Teal cells show scores of 80 or higher with your current settings. The summary gives the longest continuous stretch of at least two hours that both runs favor, taking the earlier start in a tie. If the latest forecast alone offers a stretch, it stays visible. Tap a column to inspect the latest wind and gusts at that local hour.

The rows compare the same camp, model point and UTC times from two consecutive runs initialized 12 hours apart. Both run times are shown on the camp’s clock. The current day uses only full remaining hours from 9 AM through 4 PM. The comparison needs at least two such hours and a usable current forecast. Missing earlier runs, different model points or incomplete hours can hide it. Private pins retain only their own current forecast.

Two runs from the same model can share errors. The [December replay](hour_agreement.md) gives a reason to look at both forecasts and keep your options open. The comparison never changes the latest scores, a saved plan or an alert. Run `node research/check_hour_agreement.js` with the complete local atlas, Playwright Core and Chromium to check the controls offline.

### Hours between model steps

On days with coarser coverage, **open circles** mark scheduled model steps on both lines. **≈** beside an hour in the table means Open-Meteo estimated that value between steps. Select an hour or drag the slider to check. The filled dots follow your selection. The schedule applies to listed camps and private pins with saved forecasts.

The clock starts when the model run begins. It gives hourly steps through hour 90, three-hour steps through hour 144 and six-hour steps afterward. A new forecast can change the spacing at the selected hour. Wind and gust values between steps still count toward the score. Treat a precise start or end time on later days as tentative. [See how much the choices changed](steps.md) with a different interpolation.

With a complete local atlas, Node, Playwright Core and Chromium, run `node research/check_steps.js` to check seven dates in both Baja time zones offline. `node research/check_field_pins.js` checks the change from three-hour to hourly coverage on a synthetic private pin.

### Checking the local build

Run `python research/atlas_history.py` from the project root to check the installed file. It works offline. For a past cutoff use a complete UTC time, for example `python research/atlas_history.py --by 2026-12-30T20:24:00Z`. A past check considers records completed by the cutoff. It cannot verify what was in another browser or on another device. Times before recording began are unknown.

Every `python research/sites.py` build, including `--refresh`, checks the weather embedded in the HTML and reads the installed file back to verify its digest. Separate start and finish records go in the private `data/sites/builds` directory. They hold UTC clocks, build mode, a forecast point set identifier, digests and outcome fields. They do not contain names, coordinates, URLs, personal pins or travel decisions. Leave them with the private archive. The records rely on a filesystem that supports hard links. If history storage fails, the builder warns and still attempts to deliver a working map.

With Node.js available, the builder compiles the combined browser script before inserting local data or replacing either output. A syntax error, timeout or failed checker leaves both files intact and records a failed render when history is available. The reported line counts from the start of the combined script. A Python-only machine prints a skip notice and can still refresh. File and syntax checks alone cannot confirm that the controls work. Open the atlas after a code change. Run `node research/check_card_roads.js` with the original private replay inputs, Playwright Core and Chromium to test road warnings, distance entry and saved plans offline.

- **First confirmed** means the earliest verified build on record for each issue. A later cached rebuild cannot establish its first publication time. The forecast receipt clock has one-second resolution. Only a receipt stamp after the build started supports the displayed timing bound.
- **Ready** means the recorded forecast matched the original archive for the current roster and was usable when the file was checked. The report checks its age again at the requested cutoff. A forecast expires 24 hours after initialization. A failed refresh can install an older forecast marked **fallback**. A page without weather is **map_only**.
- **Unfinished** means the start has no completion evidence by the cutoff. Check the running process before retrying. A failure before replacement leaves the old HTML in place. An unconfirmed readback means the installed bytes could not be verified. A later successful build can restore confidence without erasing the earlier result.
- **Other roster** and **unmatched** records cannot establish readiness for this request set. The check excludes historical recovery files. If an original was removed or the roster changed, inspect those inputs before interpreting a gap.

Exit code 0 means the last confirmation has a usable matching forecast with no later unresolved attempt. For the live check the file must also match its recorded digest. Code 1 means readiness could not be established. Code 2 indicates a clock, storage or validation error. A successful check does not establish whether newer data are available online. See the [December evidence](atlas_history.md) for the distinction between download, local build and display.

### When the atlas file is busy

The builder verifies identical HTML and GeoJSON files in place. Their modification times stay the same. Use the **Last confirmed file** time from `python research/atlas_history.py` for the latest successful check and the forecast issue time for its age. A fresh local check cannot make yesterday’s forecast current.

For changed output the builder writes a temporary file beside the original and replaces it in one step. It retries Windows access errors 5, 32 and 33 during output inspection, replacement and readback. Each file shares five waits of 0.1, 0.2, 0.4, 0.8 and 1 second across these steps. This can add up to five seconds of sleep for both files together. File operations take additional time. Waiting for the file makes no weather requests.

- If the build finishes, **unchanged** and **replaced** describe what happened to each file. Check the separate weather status for fallback or stale forecasts. The history summary counts actions and retries only where recorded. Older receipts remain valid.
- If access stays blocked, close any program holding the output open, check local permissions and run `python research/sites.py` with the cached data. Then run `python research/atlas_history.py`. A failed replacement preserves the previous HTML. The separate GeoJSON may already have changed. A failed readback leaves the page unconfirmed.
- Only one builder can run in a folder at once. A competing command exits before selecting weather or starting a receipt. Let the active build finish. The operating system releases the lock when the process closes. Leave the empty `.atlas-builder.lock` file in place.

See the [replay of delayed departure checks](build_waits.md) for the difference between a computer update and a traveler opening the file.

### Compare the upwind shoreline

Select a camp, open **See more** and choose **Wind outlook**. Under the hourly slider, open **Upwind**. Move the slider or select a column in the table to compare the same hour. Both strips look toward the direction the wind comes from. Start at the left edge of each strip and follow it out to 10 km. Tan means land. Each step gets bluer as more of the three samples fall on ocean.

**Varies by direction** means the difference between the pin and the model point changes if the wind turns one compass step. Open the row to see the forecast in the middle and a 22.5° turn on each side. **No clear gap** means neither map meets the strong contrast rule. **Maps differ** means they disagree about whether or where there is a strong contrast. These examples can miss larger turns, as the [station replay](direction.md) illustrates.

The three directions appear only when both maps put the pin on land, agree on a strong contrast for the forecast and have data on either side. They use the saved map samples. Nothing is sent when you change the hour.

**More water** appears when at least 75% of samples at one point and at most 25% at the other fall on ocean. The strips use GSHHG. Where a second coastline is available, the text gives the same percentages from OpenStreetMap. **Depends on shoreline** means the strong contrast changes with the map. A pin warning takes priority over either label. A high percentage can include water beyond a headland. The [station comparison](shore_pair.md) explains why these samples leave scores and recommendations unchanged.

In **Campsite details**, open **Compare shorelines** above the local road map. OpenStreetMap supplies the water shading. The dashed purple line traces the shoreline used for the Upwind strips. Use **1 km** for a closer look or **4 km** to see more of the coast. The comparison opens automatically when the maps disagree at the pin or both put it in water. It also works on the maps at both ends of a trip. Verify the actual parking spot independently.

The strips work offline. They disappear if either point moves, the forecast has a warning or there is no usable direction for the day. Calm hours show no directional comparison. The regular forecast refresh reuses exact coordinate matches across runs.

To rebuild after a point changes, use the saved roster, a complete cached forecast and the existing [geography environment and shoreline archive](exposure.md#reproduce-the-experiment). The optional layer builder reads only local files. The normal atlas build needs no additional packages. Keep `data/sites/atlas-upwind.json` and the measurement records private.

```powershell
& data/experiments/exposure-v1/env/Scripts/python.exe research/upwind_layer.py
python research/sites.py
node research/check_upwind.js
```

For the optional second shoreline, run the following after building the Upwind layer and matching local maps. This uses the same Python 3.12 geography environment with the existing [road tools](roads.md#what-was-checked). The private `atlas-shore-pair.json` file includes positions and geometry. A missing or invalid comparison file leaves the original maps and forecast usable. A changed forecast point suppresses the hourly comparison while the local map remains available.

```powershell
$env:PYTHONPATH = (Resolve-Path "data/roads/env/Lib/site-packages").Path
& data/experiments/exposure-v1/env/Scripts/python.exe research/shore_pair.py data/roads/dec15
python research/sites.py
node research/check_upwind.js
```

### Updating a paused plan

If a wind check has paused, open **Review plan**. When a newer run is eligible, choose **Update wind** while connected. Opening the plan alone sends nothing. The button requests the catalog forecast from Open-Meteo using the rounded points described [below](#updating-wind-on-the-road). Your current camp choice, private pins and saved plan stay on the device.

**Back to plan** returns to the saved decision. A wind warning appears on the update screen and the plan shows which hours changed. The original destination stays saved. If you are still at the starting camp, use [Check before leaving](#check-before-leaving) for the latest comparison. Even after the first daytime hour begins, a newer forecast can flag trouble later in the trip.

**Cancel** keeps the prior forecast. After an interruption choose **Retry wind update** to recheck any complete groups first. If the update is unavailable, open **Forecast details** for the clock and file instructions. When another tab already has a newer file, use that tab. Check the [December replay](reconnect.md) for two examples with the actual forecast receipt times.

### Updating wind on the road

Open **Menu → Forecast & updates** and select the forecast age. When a newer full run is eligible, or the file has no wind, choose **Update wind in this browser** while online. Opening the map, changing filters, choosing a camp and reading the timing panel work offline. This updates only the catalog. [Private pins](#private-pins-and-verification-photos) have their own request buttons. Check the device clock first.

The catalog update requests approved forecast points rounded to 0.01° from the [Open-Meteo Single Runs API](https://open-meteo.com/en/docs/single-runs-api). The provider receives approximate locations and normal connection information including the IP address. Requests omit credentials and the referring page. They contain no campsite names, exact pin fields, selected camp, saved trips, unverified map leads or device location. Use the service within its [terms](https://open-meteo.com/en/terms).

Each group of up to 40 points must pass the run, clock, grid, unit and hourly checks before the next request. **Cancel** leaves the loaded forecast in place. An interruption or two-minute timeout pauses picks and new checks. If the new run has missing wind values, try again later. A response with missing values cannot tell us when complete data will arrive.

Choose **Retry wind update** when connected. The browser rechecks saved groups for the same model run and point list, including their receipt times and SHA-256 digest. If those checks pass, the request starts at the first missing group. A new run, changed point list, unreadable group or disagreement at a shared grid point requires a fresh set. A complete forecast always needs every group. Partial data never supply scores or change a saved plan.

Success refreshes scores and checks your saved plan without redirecting a trip. The station overlay, access notes, map layers and computer archive still use the last computer build. Only the computer maintains the research record.

The browser stores the current response and, when possible, one adjacent response under `baja.wind.weather.v1`. After a failed attempt it can also keep the fully checked groups for a retry. Closing a tab mid-download can lose progress. Reopen the same file in the same browser. If storage or the browser digest is unavailable, expect to request all groups again. The computer has a separate [download cache](#interrupted-forecast-downloads).

### When did the last update fail?

Open **Forecast details** or **Menu → Forecast & updates**. **Download complete** belongs to the saved forecast. **Run to request** identifies the model start the next catalog download would ask for. Eligibility means a request can start. Some hours may still be missing.

**File update failed** records a download or validation failure on the computer that built the atlas. **Browser update failed** records a failed request in the browser. The panel and paused plan show the attempt in your selected camp's time zone, or UTC without a current camp. Copies on separate devices can have different histories. A browser retry checks browser storage only.

If the requested run has changed, choose **Get newer run**. It starts a fresh set of requests. An offline rebuild, reopening a tab or pressing **Cancel** cannot create a new failure time. An older marker, invalid clock, process interruption or storage failure can leave the time unknown. A successful update removes the warning. These labels do not change the saved trip, trigger a request or estimate when missing hours will arrive.

The computer stores `failed_at` in the matching pending forecast. The browser keeps `failedAt` alongside `failedFor`. A time is displayed only when it fits the attempted run and the active forecast's receipt. The station archive records its own requests separately. [Try the Python example](learning.md#118-can-i-resume-the-download).

### When to try again

After a response with missing wind values, look for **Suggested retry** in **Forecast details**, the update result or a paused saved plan. The atlas adds ten minutes to the failed request's recorded finish and rounds up to a whole minute. The time follows your current camp, or UTC if you have no camp selected. You can select **Retry wind update** sooner. After that time the hint changes to **Try again when online**. Returning to the tab updates the hint. There is no background request.

The suggestion applies only to a timed failure for the run you can still request. A newer connection error replaces the advice. A conflict, unknown clock or retry time that reaches the next run's eligibility leaves the hint blank. **Get newer run** starts over after the run changes. The usual checks still apply before comparisons resume. [Work through a retry across midnight](learning.md#164-when-can-i-check-again).

Ten minutes is a practical interval between manual checks. It gives no guarantee about the next response. We reviewed all 73 accepted December 2026 station runs. Six had incomplete responses in quarantine. Four of those six had another incomplete response at least ten minutes after the first.

| Model starts, UTC | Accepted runs | Runs with missing values on an earlier attempt | Incomplete responses | Runs with another incomplete response at least ten minutes later |
| --- | ---: | ---: | ---: | ---: |
| 00 and 12 | 36 | 4 | 11 | 2 |
| 06 and 18 | 37 | 2 | 12 | 2 |

The request intervals varied. An accepted response tells us when that request succeeded. The first moment the data became available is unknown. The atlas asks for 216 hours at different points, so these counts cannot predict the success of a browser retry. The station collector and its schedule are unchanged.

To reproduce the counts, run this read-only query on the station archive. The month refers to the model start. Multiple responses to one run contribute only once to the last column.

```sql
WITH gaps AS (
  SELECT source_key, count(*) AS rejected,
         unixepoch(max(fetched_utc)) - unixepoch(min(fetched_utc)) AS span_s
  FROM quarantine
  WHERE reason LIKE 'IncompleteForecast %'
  GROUP BY source_key
)
SELECT CASE WHEN substr(r.key,16,2) IN ('00','12') THEN '00 and 12'
            ELSE '06 and 18' END AS starts_utc,
       count(*) AS accepted_runs, count(g.source_key) AS runs_with_gaps,
       sum(coalesce(g.rejected,0)) AS incomplete_responses,
       sum(CASE WHEN g.span_s >= 600 THEN 1 ELSE 0 END) AS repeated_after_10_min
FROM raw AS r LEFT JOIN gaps AS g ON g.source_key = r.key
WHERE r.key LIKE 'ifs/2026-12-%'
GROUP BY starts_utc ORDER BY starts_utc;
```

Reopening rechecks the roster, hourly values and receipt times before using a newer copy. If two copies of the same run disagree, comparisons pause. An unreadable browser copy falls back to the file. A storage warning can mean that closing this tab will discard new weather or a failed attempt. A phone file viewer may block scripts, connections or storage. Keep a current copy from the computer as a fallback.

The [December analysis](daylight_gap.md) measures time without a current file. A browser update can only help if the device has a connection. Run `node --test research/test_browser_weather.js` for synthetic checks. With the matching local archive and Playwright Core, `node research/check_browser_weather.js` replays an interrupted download, retry and saved decision in isolated offline contexts.

### Using more than one tab

An update in another tab of the same atlas can reach this tab through shared browser storage. The atlas rechecks the data when notified, on returning to the tab, during the minute check and before saving or checking a drive. It requests no additional weather to do this. A failed update pauses new comparisons. A successful one checks your saved plan without changing the destination.

If you had a comparison open, choose **Compare again** after a wind update. Check your dates and reenter any road and setup assumptions. A new plan saved elsewhere takes precedence over an older preview. [See how often previews differed](shared_wind.md).

Tabs need the same weather points and access to the same browser storage. Separate devices, browsers and some local file viewers keep independent copies. Check the run time in each. Reload the file after a computer refresh.

### Opening a newer atlas file

Open the updated file after transferring it. If an older tab says **Newer atlas opened**, switch to the newer tab or reopen the updated file. **Forecast details** shows the time of the newer model run in UTC. An older comparison pauses even if you click **Save** before the notice appears. You can still use the map, read a saved plan and log how the wind feels. A check-in from the paused tab records the reason it lacks a forecast match.

The notice leaves the map position, ★ filter and saved destination alone. The newer tab checks an existing plan for major wind changes. For the latest access notes, use the updated file. If you choose **Update wind in this browser** from the older tab, a complete update can restore comparisons there. Check the dates and enter drive assumptions again before saving.

Both tabs need this feature, matching rounded forecast points and shared local storage. A small local record holds the model and download times under a key derived from those points. The atlas checks coverage, timing and agreement at shared cells before announcing a run. It ignores the notice after the run reaches 24 hours. Opening another copy of the same run leaves picks available. A file copied in the background cannot announce itself. Check the run on each device and reload older copies when first upgrading. The notice sends no requests and records no opening time.

The [offline transfer check](check_file_update.js) uses isolated browser storage and a temporary copy of the local HTML. See the [replay and limitations](shared_wind.md#opening-a-replacement-file).

### How much did a retry request?

The [offline replay](check_browser_weather.js) uses all 16 original downloads in the [fixed December archive](cache.md). For each issue it supplies the first group, interrupts the second before the response arrives, reopens the browser storage and retries. It checks the request sequence, forecast initialization, both batch receipt times and the location, speed, direction and gust arrays for every site against a full Python decode. It uses archived timestamps to test preservation. No travel decision or elapsed download time is inferred.

All 16 runs matched. Each retry requested 22 points and reused 40. Across the [16 retries](summary/weather_retry.csv), the response bodies contained 2,556,698 bytes versus 7,225,678 bytes for requesting both groups again. That is 64.6% less on the retry alone. The comparison counts UTF-8 JSON before transport compression. It excludes headers, the first attempt and any partial network transfer. A failure in the first group leaves nothing to reuse.

Run `node research/check_browser_weather.js --table` against the original private archive and local build to regenerate the public table on standard output. Omit `--table` to check it and run the interactive tests. The replay also needs Python, Node with Web Crypto and Playwright Core. [Try the counts in Python](learning.md#80-how-much-do-we-download-again).

### Checking a saved forecast

The forecast age under **Menu** counts whole hours since the IFS run started. Open it to see when the last batch arrived, when the next full run becomes eligible and when comparisons pause. [Station report ages](#station-distances-for-a-move) use the observation clock. Each camp's hourly chart uses local time.

During the six-hour update window, look beside the current camp or saved decision for **Update help**. The time shown is the forecast cutoff. The separate 5 PM trip review stays tied to your last planned date. The comparison dialog shows the cutoff too. With an active camp in one state and a saved plan in the other, the home screen shows both clocks. BC means Baja California and BCS means Baja California Sur. The two clocks can agree in summer.

With no camp or plan, a dot on **Menu** points to the forecast status. Select the forecast age for both local clocks and the UTC record. Opening these instructions leaves saved decisions alone. [One missed check](delay_study.md) can change which hours trigger a review.

For an optional offline test use `node research/check_deadline.js` with a complete local atlas downloaded before the update window, both states represented, and `playwright-core` with Chromium. It runs in new isolated contexts at eight widths.

| What you see | What it means |
| --- | --- |
| IFS 9 km | The file is within the first 18 hours of this run. |
| Check for update | The following run starts 12 hours later and becomes eligible after another six hours. A download may still be pending. The existing rankings and plan checks continue until the cutoff. |
| Refresh failed | An update failed. Browse the saved forecast for reference. New comparisons and forecast checks pause immediately. |
| Forecasts disagree | Two copies of one run disagree. Wait for the next complete run. |
| Old forecast | At 24 hours the atlas pauses rankings and new plans. The calendar goes back to the dates saved at download. Check the year and date on the selected day. |
| Expired forecast | All 216 hours have passed. The forecast is historical. |
| Check device time | The download appears more than five minutes in the future. Check the device date, time and time zone. |
| No saved forecast or Incomplete forecast | Use the map and access notes until a complete forecast can be loaded. |

An open tab checks the hour and forecast status once a minute, on focus and when the browser restores or shows the page. These checks read the device clock and the active forecast. Reload after a successful computer update. If you carried a copy on a phone, replace it to get new camps, maps and station reports. Browser storage can depend on the file location. Keep the same location and browser when possible.

If a comparison expires while you edit, the atlas removes the save action. Your existing decision and any recorded warning stay available. A scheduled review or access change may still need attention while wind checks are paused.

### Interrupted forecast downloads

The following recovery steps apply to the computer's collection job. A [manual browser update](#updating-wind-on-the-road) uses separate storage.

If the connection drops, keep the atlas and its cache in place. The next scheduled refresh can resume the download. To retry manually once the connection returns, run `python research/sites.py --refresh` from the project root when another refresh is not running. Reload the local HTML file in the same browser after success.

The atlas requests up to 40 distinct rounded weather points per batch. A private file in `data/sites/forecasts/pending` marks the attempt before the first request and retains each complete, validated batch. A retry rechecks the initialization, exact point list, URLs, receipt clocks, digests, grid positions, UTC series, units and values. It starts again if the pending file is damaged or if the issue or set of requested points changes. Conflicting hourly series at the same returned grid point require a fresh set. Older incomplete downloads stay outside the published cache.

The last batch's receipt time marks when all forecast inputs were available. Each batch keeps its actual retrieval time. The refresh validates the whole set before replacing the forecast file. A complete pending set can be published on retry without another request. The completed file takes precedence if a duplicate pending copy survives an interruption.

After a failed attempt, `python research/sites.py` can rebuild offline from the last matching complete snapshot. The warning and nonzero exit persist while a newer attempt remains incomplete. New picks and plan checks pause. The saved decision, map, campsite evidence and older hourly outlook remain available. If a site list change leaves no matching snapshot, the builder preserves an existing atlas backed by an earlier cache. A copy already open in a browser cannot show a new failure or recovery until the file is rebuilt and reloaded.

### Missing campsite forecasts

Open **View plan** or **Review plan**. If two completed wind checks were more than one 12-hour cycle apart, **Last gap** gives the number of unchecked runs. Expand it for their initialization times in UTC. A successful check today cannot tell you what warning an earlier forecast might have raised. The gap alone never changes your plan or adds an alert.

This records what the browser checked. A file might have been downloaded but never opened. A failed or paused review does not advance the check time. A later successful check retains the most recent gap until a new gap or decision replaces it. A wind warning still keeps its original check time. The optional `lastGap` field in a private export holds the model start times on either side. Older plans have no record of earlier gaps.

**Archive check.** Run `python research/camp_history.py` offline. It uses the current roster's opted-in rounded points. It checks each expected 00 and 12 UTC issue from the earliest matching completed filename through the latest eligible issue. Before that first file, or while another set of points was in use, coverage cannot be inferred. A successful atlas refresh prints a short notice when the preceding original issue is missing. The regular refresh continues to prioritize the current forecast.

**Research recovery.** After a live refresh, `python research/camp_history.py --recover 1` requests at most one missing historical issue, newest first. Change the limit for a longer outage. This sends the same rounded points to [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) and waits at least eight seconds between requests. Review [service terms](https://open-meteo.com/en/terms) before using a larger roster or changing frequency. A missing issue becomes eligible for this command only once its 24-hour operational window has ended.

Each completed batch keeps its actual UTC receipt, response, request URL and digest under the private `data/sites/history/retrospective-camps-v1` directory. A retry validates and reuses complete batches. It never incorporates pending live batches or replaces an existing file. If a check fails, investigate the local record before retrying. Late files cannot supply map scores, previous-run comparisons, alerts or a live replay. An original gap remains an original gap.

Exit 0 means every expected slot has a verified original or complete historical copy. Exit 1 means some slots still need a live refresh or historical recovery. Exit 2 indicates a validation, storage or network error. This coverage check is separate from the [station queue](#is-collection-due). See [the archive study](cache.md) for the difference between file coverage and availability during a trip.

## Wind check-ins

Open **Menu → Wind check-in** or expand **Camp forecast** at your current camp. Choose the listed camp or private pin where you are, rate the wind outside and optionally describe your shelter. Select **Save check-in** while you are there. The time comes from the device clock at save. The selected camp controls the local time zone. Picking a different camp in this form leaves your current camp and saved plan alone.

For a useful record, try checking in at similar times on calm and windy days. Answer before looking at the score when possible. The report describes a moment at your spot. The score covers a model hour and the gust can reflect a longer period. A report cannot tell you what another camp felt like.

**Why now?** Pick the main reason if you like. Choose the first option after Skip if you picked the time in advance. You can also record that you had a moment, noticed the calm or wind, or checked because of the forecast. Opening the meter guide never chooses a reason. Every new form starts at **Skip**. The reason stays with the private entry, including in history and the JSON export. It leaves the forecast, scores and saved plan alone.

**Forecast match.** A usable run must have arrived strictly before the hour began. If the current run arrived during the hour, the atlas can use the immediately preceding full issue while it remains current. For a failed update, disagreement, stale file or missing match, you can still save your impression. The log never fills an earlier gap from a later download. [December coverage](checkin_coverage.md) · [Python example](learning.md#85-which-forecast-came-first)

**Private storage.** The browser saves each entry separately, including the camp name, identifier, pin precision, UTC time, local clock, shelter, rating and preferences. A matched entry includes the IFS grid location, initialization, receipt, target hour, speed and gust in km/h, direction in degrees and unrounded version 1 score. The grid represents the forecast area. The atlas never requests a GPS reading. Keep the export private because it reveals where and when you stayed.

Open **Past check-ins → Export private JSON** before moving or replacing the file, changing browsers or clearing storage. If storage fails, export before closing or reloading the tab. **Delete** followed by **Confirm delete** removes a single check-in from this browser. Earlier exports retain their copies. Resetting the map and clearing saved plans leave the log intact.

### Recover an unsaved check-in

If you see **Kept in this tab only**, keep this tab open. **Export unsaved** downloads the temporary entries as a private JSON file. This works offline. Do it before a reload, closing the tab or clearing storage. A wind check-in export can be read by the Python summary below. It cannot be imported into the map as a pin backup.

Once browser storage is working, select **Retry save**. This retries all temporary check-ins in this tab. If you closed the form, reopen **Menu → Wind check-in** in the same tab. The count shows how many remain unsaved. A partial success leaves the others available for another retry or export. Check **Past check-ins** for the saved entries.

A retry preserves the time, camp, exposure, preferences and any forecast attached to the original record. It also preserves a missing forecast. Starting over can select a different hour, as the [December replay](log_recovery.md) illustrates. A conflicting copy already stored under the same ID stays untouched. The tab shows and exports the temporary copy. Keep that backup separate until you resolve the conflict. **Discard tab copy** removes the temporary entry after confirmation.

### Restore wind check-ins

1. On the original device, choose **Menu → Wind check-in → Past check-ins → Export private JSON**. If an entry is only in the tab, **Export unsaved** can also save just those entries. Keep your original files private. They can reveal the times and places you stayed.
2. On the receiving device, open **Menu → Wind check-in → Restore → Choose JSON files**. Select your own wind log exports, including overlapping files if needed. The preview works offline. **Back** or Escape cancels a preview without saving.
3. Check **Missing here** and open **Review entries** for names and local times. Previously deleted entries may be missing too. If you want to keep them deleted, back out and choose a newer export without them.
4. Select **Restore** with the missing count to add those entries. Choose **View past check-ins** to review them. Keep the files until you have reopened the atlas and confirmed your history.

Identical entries with one ID count once, even if the file order differs. Two readings in one hour can have different IDs. The atlas leaves both intact. Conflicting copies of one ID and unreadable records at that ID are skipped. Keep the original files to reconcile them. **In this tab only** means a matching report is awaiting **Retry save** on the check-in screen. Existing records are never intentionally replaced.

If a selected file is damaged, contains unexpected fields or fails a clock, unit or score check, the entire selection stops before saving. Try each original file separately. A change in another tab prompts a new review. After an interrupted write, the preview checks which entries are still missing. Retry those entries when storage is available, or choose the files again after reopening.

The restore keeps the original time, preferences, camp name, meter details and forecast match, including missing weather. It cannot recreate a deleted pin or change its verification. For positions, notes and photos use **Pins → Restore missing points** with a separate pin backup. [Compatibility results](log_transfer.md) · [Python exercise](learning.md#152-which-check-ins-should-be-restored).

### Summarize a private wind log

Run the [offline summary](checkins.py) on one or more exports from the same traveler. Substitute local paths.

```sh
python research/checkins.py first-export.json later-export.json
```

The summary checks each record and recomputes scores from unrounded wind and the saved thresholds. Overlapping files count identical IDs once. Conflicting copies stop the summary. Use a fresh export alone if you have deleted entries. The first check-in per camp and UTC hour counts, even without a forecast. Exact time ties use the entry ID. The table separates 9 AM–5 PM local from other hours. Counts describe self-selected reports. They do not calibrate the model, change the planner or enter the station study.

The **Why now?** table splits those first reports by reason and feeling, across all hours. The last column counts entries with no forecast at save. Those entries also count toward the feeling totals. Earlier entries and skipped answers appear as **Unspecified**. The optional JSON field `reason` accepts `planned`, `free`, `calm`, `windy` or `forecast`. A second table covers the independently selected first meter readings. The two tables can include the same check-in. Read them separately. Neither records times you meant to check in but missed. [See how selective timing affected an airport comparison](report_choice.md).

For testing, run `node --test research/test_wind_log.js` and `python -m unittest discover -s research -p test_checkins.py`. With a current private atlas, Playwright Core and Chromium, run `node research/check_wind_log.js` for offline tests in fresh browser contexts.

### Checking in at a private pin

1. Open your saved camp in **Pins** and tap **Wind check-in**. The form selects that pin. Alternatively, use **Menu → Wind check-in → My private camps** to record your impression before looking at the forecast. Water stops and unexplored areas are separate. Save a camp pin at your actual spot first.
2. Rate the wind and save. This works offline even with no forecast. Only that pin’s saved wind can supply a match, subject to the same cutoff as a listed camp. If you tap **Get wind** at 11:05, the new forecast cannot count as an advance prediction for 11 AM. A check-in never downloads wind or verifies a visit. **Verify camp** still requires a photo.
3. Open **Past check-ins** to review or export reports. A pin backup and a check-in export serve different purposes. Keep both private. After removing a pin, delete individual reports separately if you want them gone.

Each saved position gets a local identifier derived from the random pin ID and exact coordinates. Renaming the pin preserves the identifier. Moving the pin changes it even within one rounded forecast point. Restoring the same backup at the same position preserves it. Recreating the pin from scratch gives it a new identity. If another tab changes the name, state or position while you fill out the form, reopen the updated pin before saving.

The check-in export includes the name as entered, the position identifier, the time, and any matched model point. It omits the original pin ID, exact coordinate fields, photos and pin notes. The exported details can still reveal your location. Use the current atlas and [summary script](checkins.py) for records with `precision="pin"`. Older builds may skip those rows or reject a mixed export. Python prints separate tables for private pins and listed camps. [Try three invented check-ins](learning.md#113-which-check-ins-count-after-a-pin-moves).

With a private atlas, run `node research/check_pin_log.js` for synthetic offline checks. Add `--roster` to replay the embedded camp forecasts through simulated private pin downloads. This requires a forecast with at least one full hour remaining after the receipt hour and before expiry. Neither test sends coordinates or records a real check-in.

### Plan a meter reading

Open **Menu → Wind check-in**, choose your camp or private pin and expand **Plan a meter reading**. The suggested time is shown at camp and in UTC. The dates can differ. For a ten-minute average ending at 11:40 AM, have the meter running by 11:30 AM. Change **Example average** to see another start time.

**Start now** means a full average can still finish during the target minute if you start immediately. If you start at 11:30:20, wait until 11:40:20. Once the start minute passes, **If already running** keeps the original time visible and **Starting fresh** shows the next start and reading times. At 11:38 with the meter off, look for 12:30 PM and 12:40 PM. Check the date and GMT offset if the clock changes. The guide cannot sense when the meter starts. Always allow the full averaging period. [See the timing examples](meter_start.md).

**Target minute → Auto** follows the nearest station in the saved atlas. For SMN it uses :40, since :45 can land exactly between two reports. For SEMAR and airports it uses :45. Choose **:40 past** or **:45 past** yourself if needed. Changing camp or starting a new check-in resets this choice. To coordinate two meters, agree on a single UTC time and averaging period and check both clocks.

The station name and straight-line distance explain the suggestion. The station could be far away or have different exposure. **Archived station** means its last report is at least 24 hours old. The guide keeps the saved reference while offline. If the reference is missing, inconsistent or dated in the future, Auto uses the :45 airport example and shows that no station reference is available. The guide requests no device location, downloads nothing, sets no alarm and saves no data.

When the [station card](camp_stations.md) offers **Another station**, the guide also shows its name, network, distance, report age and suggested minute. Look for **Use :40 past** or **Use :45 past** if that minute differs from your current target. Tapping it selects the same manual choice as the dropdown. Check the start time again, especially if the meter was off. The button checks that the station is still available before changing the target. Your manual choice stays put if the station later ages out. Choose **Auto** to return to the nearest station's timing.

The [camp timing replay](meter_camps.md) found more possible matches when the second station used a different schedule. Many reports arrived hours after measurement. Use the guide to plan a comparison you can make later. Matching the minute cannot establish matching wind at camp.

The [December comparison](meter_networks.md) used daytime hours from 9 AM to 5 PM at six stations per network. Other stations may follow different schedules. The [airport study](meter_clock.md) found that even a minute could affect matching. Use the actual time of your reading, even when early or late. Wind scores and recommendations are unchanged.

### Recording a meter reading

1. Open **Wind check-in**, choose your actual camp and rate the wind. Without a meter, save as usual.
2. When you read the display, tap **Add a meter reading taken now**. This marks the end time using your device clock. You can type the numbers afterward. The camp stays fixed until you **Remove** the reading. Remove also clears the fields so you can start over.
3. Enter speed and choose the unit on the display. Select the averaging period if known. Use **Instant** for a spot reading and **Unsure** when the period is unknown or unavailable in the menu. Enter a peak only if the meter gives the maximum over that same period. Leave an all-day maximum out of a ten-minute reading.
4. If known, enter the sensor height in meters above ground and the direction the wind comes from in degrees true. Leave direction blank if the reference is uncertain. An optional short meter label helps distinguish devices across visits. Keep personal details out of the label.
5. Select **Save check-in**. The result shows the reading in the original units and a conversion to mph. The forecast still belongs to the hour you saved the check-in. The log uses no device connection, GPS or background sampling.

**Which hour counts?** The example period in the planning guide never fills in the actual reading. Choose the meter's real averaging period. The form shows when to save or explains why the average falls outside the check-in hour. You can still record it. Suppose you tap at 11:08 AM and save at 11:12 AM. A ten-minute average began at 10:58 AM, so the meter record is outside the check-in hour. A five-minute average would fit. A reading taken at 10:59 and saved after 11 also stays separate. The forecast shown for the check-in still needs to have arrived before 11 AM. [Try the timing check in Python](learning.md#114-does-the-whole-meter-reading-fit-in-the-hour).

**Average within the forecast hour** describes time coverage only. Near the van, sensor height and obstructions can change wind substantially. The [forecast gust interval](gust_timing.md) is unresolved. Neither measured speed nor peak changes scores, verifies a visit or triggers a relocation.

**Shelter at the meter** describes how exposed the instrument was to the wind during the reading. Pick **Out in the open**, **Some shelter** or **Well sheltered** only when you know. If you sat behind the van and the meter was in clear wind, choose **Well sheltered** for yourself and **Out in the open** for the meter. Leaving it blank keeps the exposure unknown. It never inherits your personal shelter. Removing a reading clears the selection.

The optional top-level `meterExposure` field accepts `open`, `partial` or `sheltered` only with a meter reading. Older entries and skipped answers lack the field. In the Python summary, **At meter** groups first readings by exposure. **Within hour** counts averages contained in the check-in hour with a forecast match. **Both known** counts readings with both shelter descriptions and **Different** counts disagreements among them, including readings without forecast matches.

**Private export.** The optional `meter` object retains the UTC tap time in `observed`, separately from the check-in's `recorded` time. It records speed and optional peak in the chosen unit, period in seconds (zero for instant, null for unsure), optional `heightM`, `fromDeg` and the instrument label. Keep the original meter file if available. The atlas cannot check the device's own clock or averaging definition. Use the current build to review meter fields. Older builds may only display the impression and forecast.

The [summary](checkins.py) keeps the earliest meter reading per camp and UTC observation hour independently of the earliest impression per save hour. Ties use save time then entry ID. All readings remain in the export, including simultaneous devices. For multiple instruments, keep their individual rows for analysis. The aggregate table counts instant and unknown periods separately, then intervals outside the check-in hour, then contained averages with or without a forecast.

Run `node research/check_meter.js` with Playwright Core and a private atlas with two usable hours after receipt. The check uses simulated measurements and isolated browser profiles. Add `--roster` to check unit conversion and timing against every embedded camp forecast with at least one full hour left after receipt.

## Wind comfort

Select **Comfort** for seven days of scores or **Wind** for daytime means and peak gusts in mph. Select a day to update the chart and hourly table. Select an hour to move the chart cursor or use the slider. On small screens swipe through the columns. Arrows point toward the source of the wind. Both speed rows use the same 5 mph bands, from blue below 5 through red at 30 or more. These colors are independent of score settings. The panel also shows the highest gust for the full local date. The remaining hours today receive individual scores only. This keeps short evening windows separate from complete dates.

Both scores use the same hourly scale. Start at 100 and subtract two penalties using unrounded mph.

| Hourly input | Default threshold | Deduction above threshold | Maximum deduction |
|---|---:|---:|---:|
| 10 m wind speed | 5 mph | 5 points per mph | 75 |
| 10 m gust | 15 mph | 1 point per mph | 25 |

For example, a 10 mph wind with a 20 mph gust scores 70. The gust penalty is smaller to reflect tolerance for occasional gusts. Consecutive gust values may reflect one event because the forecast windows overlap. The score does not estimate the number of gusts.

- **Daytime** averages the eight hourly scores from 9 AM through 4 PM local time. The atlas counts hours scoring at least 80 and shows the longest consecutive stretch, taking the earliest in a tie. An hour just below 80 that would otherwise round to 80 displays as `<80`.
- **General** combines the Daytime score with the mean of all remaining hours on that same date, including early morning and evening. The default weights are 75% and 25%. A Daytime score of 70 with an average of 90 for the other hours gives 75 overall. Averaging each period first preserves the weights when local clocks change.
- **Score settings** beside the title adjusts the thresholds and daytime weight for all sites. Apply saves just those three values in browser storage where available. Defaults restores the original values in the preview. Apply confirms the change. Settings stay in the current tab when storage is unavailable. No forecast request is needed. The preview uses the first date of the selected window.

The scores describe forecast wind preferences. They leave the station study, site access flags and travel plans unchanged. A shared grid point can hide differences in shelter. Scores are uncalibrated and cannot establish safety, a probability of comfort or a worthwhile reason to move. For future evaluation, record the model run, profile and scoring version alongside the prediction and collect independent comfort observations before inspecting the score.
