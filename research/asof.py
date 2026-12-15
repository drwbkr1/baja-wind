"""Read station speeds as they were available at a fixed UTC cutoff."""
from datetime import datetime, timedelta
import math
import sqlite3


_HOUR = timedelta(hours=1)
_KMH_PER_MPH = 1.609344

# Filter by receipt before ranking revisions. A late correction must not make
# a previously missing speed available, or erase an earlier clock error.
# Keep ties at the latest receipt. Identical speeds collapse, conflicts do not.
_REPORTS = """
WITH revisions AS (
    SELECT o.valid_utc, o.speed_kmh,
           min(r.fetched_utc) OVER (PARTITION BY o.valid_utc) AS first_seen,
           rank() OVER (PARTITION BY o.valid_utc ORDER BY r.fetched_utc DESC) AS recency
    FROM observation o JOIN raw r ON r.key = o.source_key
    WHERE o.station = :station AND o.valid_utc >= :start AND o.valid_utc < :end
      AND substr(o.valid_utc, 15, 2) = '00' AND r.fetched_utc < :cutoff
), latest AS (
    SELECT DISTINCT valid_utc, first_seen, speed_kmh FROM revisions WHERE recency = 1
), identity AS (
    SELECT EXISTS (SELECT 1 FROM station_holds WHERE station = :station) AS held
)
SELECT held, valid_utc, first_seen, speed_kmh FROM identity LEFT JOIN latest ON held = 0
"""


def observations(db: sqlite3.Connection, station: str, start: datetime, end: datetime,
                 cutoff: datetime) -> dict[datetime, tuple[float | None, str]]:
    """Return (mph, reason) for each UTC hour boundary in [start, end).

    Use naive UTC datetimes. Only minute 00 reports in the interval received
    strictly before cutoff qualify. A current identity hold invalidates every
    date, including dates before the hold. An unavailable speed is always None.
    """
    if any(t.tzinfo is not None for t in (start, end, cutoff)):
        raise ValueError("Expected naive UTC datetimes")
    if end < start:
        raise ValueError("End precedes start")
    hour = start.replace(minute=0, second=0, microsecond=0)
    if hour < start:
        hour += _HOUR
    if hour >= end:
        return {}
    params = dict(station=station, start=hour.isoformat(), end=end.isoformat(),
                  cutoff=cutoff.isoformat())
    results = {}
    while hour < end:
        results[hour] = (None, "missing")
        hour += _HOUR

    # Reading the hold and the revisions in one statement gives a consistent
    # snapshot without starting or committing the caller's transaction.
    for held, valid, first_seen, speed in db.execute(_REPORTS, params):
        if held:
            return dict.fromkeys(results, (None, "identity_hold"))
        if valid is None:
            continue
        hour = datetime.fromisoformat(valid).replace(second=0, microsecond=0)
        if results[hour][1] != "missing":
            results[hour] = (None, "ambiguous")
        elif first_seen < valid:
            results[hour] = (None, "early_receipt")
        elif not isinstance(speed, (float, int)) or not math.isfinite(speed) or speed < 0:
            results[hour] = (None, "missing_speed")
        else:
            results[hour] = (speed / _KMH_PER_MPH, "ok")
    return results
