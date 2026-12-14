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
- Retrying skips completed keys and reattempts missing ones. Avoid simultaneous writers. Run `python research/collect.py --verify` for a database, digest and forecast row-count check. Use SQLite's backup API for a consistent backup when a writer might be active.

## Reading the database

`data/archive/wind.sqlite3` uses UTC timestamps without an offset. The `raw` table retains gzip-compressed responses, URLs, SHA-256 digests and retrieval times. The `panel` key's JSON info maps station IDs to source coordinates. The `events` table records per-source attempts. The `observation` table stores new or changed values. Its `latest_observation` view selects the most recent version per station and timestamp. Use that view to evaluate eventual outcomes. For any predictor derived from reports, limit revisions by actual retrieval time before the decision.

```sql
SELECT f.init_utc, r.fetched_utc, COUNT(f.speed_kmh) AS speeds,
       SUM(f.valid_utc > r.fetched_utc AND f.speed_kmh IS NOT NULL) AS future_at_capture
FROM forecast f JOIN raw r ON r.key = f.source_key
GROUP BY f.init_utc, r.fetched_utc
ORDER BY f.init_utc DESC LIMIT 8;
```

Only future targets at capture can support prospective verification. Earlier targets are useful for retrospective analysis. Score the exact issued decision separately. The collector does not issue travel advice.

## Private campsite roster

Keep the canonical roster at `data/sites/campsites.csv`. It uses UTF-8 and a header row. Each row needs the following columns.

```csv
id,name,state,region,coast,lat,lon,precision,fee_status,fee_detail,overnight_evidence,access_notes,source_url,source_date,check_url,checked_on,kind,review,forecast_point,shore
```

- Use stable IDs prefixed with `bc-` or `bcs-`, states BC or BCS and Pacific, Gulf or Inland. Store WGS84 decimal degrees. A `site` point identifies a named facility or reported pin. An `area` point is a geographic reference only. Neither guarantees access.
- `free_verified` means an operator advertises free camping or RV parking. `free_reported` records traveler evidence. `paid`, `variable` and `unknown` keep other arrangements distinct. Overnight permission, vehicle suitability, required purchases, protected-area charges and stay length need separate confirmation.
- Use `kind` values campground, host, dispersed or overnight. Set `review` to check_local, confirm_host or hold. Hold indicates a specific unresolved concern. These categories describe leads, not a booking or permission.
- Cite the primary source in `source_url`, identify its date or mark it undated, put additional URLs in `check_url` separated by vertical bars, and keep the review date in ISO format. Preserve contradictory evidence.
- Leave `forecast_point` blank or omit the column to keep a pin out of weather requests. For published locations, set it to `rounded` to include both coordinates rounded to 0.01° in requests to Open-Meteo. Rounding still reveals the general location. Keep personal travel history separate. Names, notes and IDs stay local.

- Set `shore` to `beach` when the source identifies a beachside location. Use `other` or leave it blank otherwise. A coastline, lagoon, bluff or waterfront town alone is insufficient. The tag identifies the setting. It never authorizes driving or sleeping on sand.

## Top wind picks

Select a full date and **Daytime** or **General** to compare up to three camping leads in the filtered results. The matching numbers on the map identify the picks. Click a card to view that camp. **Picks first** places them above the rest of the list, which retains free-first ordering. Selecting another scoring metric changes the comparison while keeping the open camp in view.

Only campgrounds and dispersed camps marked `check_local` with a usable forecast qualify. A hold, short parking stop or host arrangement stays out of the picks. **Free beach camps** additionally requires a beach tag and `free_verified` or `free_reported`. Each card indicates the source of the fee claim. Always check current fees, road conditions and authorized overnight parking in the site details and with local managers.

Rank by the displayed whole-number score. Ties favor free beach camps, then other free camps, site pins, and finally stable IDs. Show one representative per returned forecast grid point. Pause ranking when the forecast is stale, missing or failed, for the partial date, and when sites span different local dates at midnight. The atlas still displays available saved forecasts.

The comparison does not know the van's location, distance by road, or whether moving would be worthwhile. A high rank means relatively favorable forecast wind within this search. Small score gaps can be forecast noise. No alerts or travel decisions are issued.

## Seven-day wind outlook

Run `python research/sites.py --refresh` to update the forecast, station overlay and local files. The owner's six-hour job tries this after each station collection, even when the station command fails. The first build downloads [Natural Earth](https://www.naturalearthdata.com/) boundaries. Run `python research/sites.py` without the flag for a cached rebuild after that. Changing the set of weather coordinates requires a new download.

Open or reload `data/sites/index.html` in a browser. The map, forecasts and details work offline. External references and map links need internet access. The companion `campsites.geojson` uses longitude then latitude and includes the nearest recent station by great-circle distance at build time. The archive collector never reads the site list.

- **Timing.** The atlas requests the latest 00 or 12 UTC [ECMWF IFS run](https://open-meteo.com/en/docs/single-runs-api) at least six hours old. The shorter cycles cannot cover the whole week. The 216 hourly values start at initialization, allowing time for publication and local calendar boundaries. The heading shows the model run in UTC. The source section shows when it was saved.
- **Comparison.** Select any day in the wind panel. The list shows the mean 10 m speed and highest gust value among the eight hourly samples from 9 AM through 4 PM in each site's time zone. The separate button for today includes every hour from the current hour through 11 PM. BC uses America/Tijuana and BCS uses America/Mazatlan. Local dates may differ around midnight. Speeds are in mph. The hourly table gives wind direction as the bearing it comes from. Forecasts leave access flags unchanged.
- **Resolution.** The [IFS product](https://open-meteo.com/en/docs/ecmwf-api) reports gusts over the preceding three hours. A gust can therefore reflect conditions before the selected period. The provider interpolates the hourly timeline from coarser steps beyond hour 90. The atlas displays the distance to the chosen land grid point and flags shared grid points. A 9 km forecast can miss wind shelter at individual sites. The station overlay is for context only.
- **Recovery.** The private `data/sites/forecasts` folder holds compressed responses, request URLs, timestamps and SHA-256 checksums. Repeated calls reuse valid snapshots. A failed refresh returns a nonzero exit code and shows a warning with the last valid matching snapshot. Without a matching snapshot the failed refresh leaves the previous atlas in place. At 24 hours after initialization, the page flags the saved outlook and preserves the original dates. Reload after the next successful refresh to see new values.

Private downloads, site coordinates, the map, SQLite files and future trip logs stay outside Git. Only the generic tools, methods and previously published aggregate pilot results are tracked.

## Wind comfort

Select **Comfort** for seven days of scores or **Wind** for daytime means and peak gusts in mph. Select a day to update the list and chart. The panel also shows the highest gust for the full local date. The remaining hours today receive individual scores only. This keeps short evening windows separate from complete dates.

Both scores use the same hourly scale. Start at 100 and subtract two penalties using unrounded mph.

| Hourly input | Default threshold | Deduction above threshold | Maximum deduction |
|---|---:|---:|---:|
| 10 m wind speed | 5 mph | 5 points per mph | 75 |
| 10 m gust | 15 mph | 1 point per mph | 25 |

For example, a 10 mph wind with a 20 mph gust scores 70. The gust penalty is smaller to reflect tolerance for occasional gusts. Consecutive gust values may reflect one event because the forecast windows overlap. The score does not estimate the number of gusts.

- **Daytime** averages the eight hourly scores from 9 AM through 4 PM local time. The atlas counts hours scoring at least 80 and shows the longest consecutive stretch, taking the earliest in a tie. An hour just below 80 that would otherwise round to 80 displays as `<80`.
- **General** combines the Daytime score with the mean of all remaining hours on that same date, including early morning and evening. The default weights are 75% and 25%. A Daytime score of 70 with an average of 90 for the other hours gives 75 overall. Averaging each period first preserves the weights when local clocks change.
- **Score settings** adjusts the thresholds and daytime weight for all sites. Apply saves just those three values in browser storage where available. Defaults restores the original values in the preview. Apply confirms the change. Settings stay in the current tab when storage is unavailable. No forecast request is needed. While viewing a partial day the preview uses the next full date.

The scores describe forecast wind preferences. They leave the station study, site access flags and travel plans unchanged. A shared grid point can hide differences in shelter. Scores are uncalibrated and cannot establish safety, a probability of comfort or a worthwhile reason to move. For future evaluation, record the model run, profile and scoring version alongside the prediction and collect independent comfort observations before inspecting the score.
