# Baja Wind learning companion

## 1. Which forecasts can we actually check?

Spend five minutes on one distinction. The time a weather model starts its calculation can be hours earlier than the time we receive its output. If a run started at 12 UTC, arrived at 19 UTC and predicted 18 UTC, we acquired that estimate too late to use it for an 18 UTC decision. Its 20 UTC target was still in the future.

Run the read-only [archive inspector](inspect_archive.py) from the project root. It needs an existing local station archive. It never contacts the provider.

```sh
python research/inspect_archive.py
```

### Read one row

- **Initialization** identifies a model run. **Retrieved** gives the receipt time for the raw file. The short digest lets you identify the file within the report. Use the full SHA-256 digest from the database to verify it.
- **Slots** counts expected station and lead-hour rows, including null values. **Speeds** counts numeric values, including zero. The source uses km/h, while the atlas displays mph.
- **Future** counts numeric speed forecasts with a target strictly later than retrieval. Some of these hours have yet to happen. An observation must arrive separately. A prediction used to make a real plan must also have been available when that plan was issued.

### Why do the totals differ?

Suppose four model runs predict the same station at 14 UTC. The station reports at 14:00:05. Four forecasts can be scored against one reading. There is one distinct station-hour of evidence. Reusing that reading does not give four independent tests of a weather event.

The inspector looks for a single timestamp during the first minute of each UTC hour. A measurement a few seconds after the hour qualifies. Two distinct timestamps in that minute make it ambiguous. A later revision at the same timestamp replaces the earlier value for this coverage check. Off-hour airport reports need a different alignment rule.

### Follow a value in Python

Run this example from the root in an interactive Python session. It reads a single station forecast and its source receipt without changing the archive.

```python
from pathlib import Path
import sqlite3

path = Path("data/archive/wind.sqlite3").resolve()
db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
row = db.execute("""
    SELECT f.station, f.init_utc, r.fetched_utc, f.lead_h, f.valid_utc, f.speed_kmh
    FROM forecast f JOIN raw r ON r.key = f.source_key
    WHERE f.speed_kmh IS NOT NULL AND f.valid_utc > r.fetched_utc
    ORDER BY f.init_utc DESC, f.station, f.lead_h LIMIT 1
""").fetchone()
db.close()
if row:
    station, init, receipt, lead, target, speed = row
    print(station, init, receipt, lead, target, round(speed / 1.609344, 1), "mph")
```

Check whether the target equals initialization plus the lead in hours. Compare the target with receipt, then ask whether a camper had actually seen it. An archive can establish availability to the system. Only the decision history can establish what the planner displayed at issue.

### Where to look next

Open the private station explorer at `data/pilot/explore.html` after running the pilot. Compare two weeks at the same station. Watch how the timing of errors changes. The source for each point is the private `matched.csv`. In [evaluate.py](evaluate.py), follow `station`, `forecasts` and `ranking` to see the cleaning rules, eastward and northward components, and three-day comparisons.

The inspector's current station screen describes this snapshot only. Historical training requires a separate check of revisions and flags available at each decision. Neither a successful match nor a nearby station establishes what the wind felt like at a beach.
