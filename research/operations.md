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
id,name,state,region,coast,lat,lon,precision,fee_status,fee_detail,overnight_evidence,access_notes,source_url,source_date,check_url,checked_on,kind,review
```

- Use stable IDs prefixed with `bc-` or `bcs-`, states BC or BCS and Pacific, Gulf or Inland. Store WGS84 decimal degrees. A `site` point identifies a named facility or reported pin. An `area` point is a geographic reference only. Neither guarantees access.
- `free_verified` means an operator advertises free camping or RV parking. `free_reported` records traveler evidence. `paid`, `variable` and `unknown` keep other arrangements distinct. Overnight permission, vehicle suitability, required purchases, protected-area charges and stay length need separate confirmation.
- Use `kind` values campground, host, dispersed or overnight. Set `review` to check_local, confirm_host or hold. Hold indicates a specific unresolved concern. These categories describe leads, not a booking or permission.
- Cite the primary source in `source_url`, identify its date or mark it undated, put additional URLs in `check_url` separated by vertical bars, and keep the review date in ISO format. Preserve contradictory evidence.

Run `python research/sites.py` after edits or to refresh the station overlay. The first build downloads [Natural Earth](https://www.naturalearthdata.com/) boundaries. The generated `data/sites/index.html` is self-contained and works offline. External references and map links need internet access. The companion `campsites.geojson` uses longitude then latitude. It includes the nearest recent station by great-circle distance at build time. The overlay is a snapshot and updates when rebuilt. The archive collector never reads the site list.

Private downloads, site coordinates, the map, SQLite files and future trip logs stay outside Git. Only the generic tools, methods and previously published aggregate pilot results are tracked.
