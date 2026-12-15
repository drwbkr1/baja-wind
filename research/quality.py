"""Audit records for station collection. Quarantine is separate from usable sources."""
import gzip
import hashlib
import json

AUDIT_SCHEMA = """
CREATE TABLE IF NOT EXISTS station_holds (
  station TEXT PRIMARY KEY, detected_utc TEXT NOT NULL, reason TEXT NOT NULL);
CREATE VIEW IF NOT EXISTS located_observation AS
  SELECT o.* FROM latest_observation o
  WHERE NOT EXISTS (SELECT 1 FROM station_holds h WHERE h.station=o.station);
CREATE TABLE IF NOT EXISTS quarantine_body (
  sha256 TEXT PRIMARY KEY, compressed BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS quarantine (
  id INTEGER PRIMARY KEY, source_key TEXT NOT NULL, fetched_utc TEXT NOT NULL,
  url TEXT NOT NULL, sha256 TEXT NOT NULL REFERENCES quarantine_body(sha256),
  reason TEXT NOT NULL, info TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS quarantine_source ON quarantine(source_key);
CREATE TABLE IF NOT EXISTS collection_runs (
  id INTEGER PRIMARY KEY, started_utc TEXT NOT NULL, finished_utc TEXT,
  outcome TEXT NOT NULL, report TEXT);
"""


class IncompleteForecast(ValueError):
    def __init__(self, missing):
        self.missing = missing
        details = []
        for station, fields in missing.items():
            parts = [f"{name} at {leads[0]} ({len(leads)} missing)" for name, leads in fields.items()]
            details.append(station+" "+", ".join(parts))
        super().__init__(" | ".join(details))


def describe(exc):
    # Never truncate the list of stations affected by a single incomplete issue.
    detail = str(exc) if isinstance(exc, IncompleteForecast) else str(exc)[:240]
    return type(exc).__name__+" "+detail


class IdentityConflict(ValueError):
    def __init__(self, station, expected, actual):
        self.station, self.expected, self.actual = station, expected, actual
        super().__init__(f"SIVEA station coordinates conflict for {station}")


def holds(db):
    return dict(db.execute("SELECT station,reason FROM station_holds ORDER BY station"))


def record_hold(db, station, detected, reason):
    # Persistent across later downloads, even if the old coordinates reappear.
    db.execute("INSERT OR IGNORE INTO station_holds VALUES (?,?,?)", (station, detected, reason))


def log_rejection(db, key, data, url, fetched, exc, **info):
    digest = hashlib.sha256(data).hexdigest()
    if isinstance(exc, IncompleteForecast):
        info["missing_required_leads"] = exc.missing
    with db:
        if isinstance(exc, IdentityConflict):
            info.update(expected=exc.expected, received=exc.actual)
            record_hold(db, exc.station, fetched, str(exc))
        db.execute("INSERT OR IGNORE INTO quarantine_body VALUES (?,?)",
                   (digest, gzip.compress(data, compresslevel=5, mtime=0)))
        db.execute("""INSERT INTO quarantine(source_key,fetched_utc,url,sha256,reason,info)
                      VALUES (?,?,?,?,?,?)""", (key, fetched, url, digest,
                   describe(exc), json.dumps(info)))


def start_run(db, started):
    with db:
        return db.execute("INSERT INTO collection_runs(started_utc,outcome) VALUES (?,'started')",
                          (started,)).lastrowid


def finish_run(db, run_id, finished, outcome, report):
    with db:
        db.execute("UPDATE collection_runs SET finished_utc=?,outcome=?,report=? WHERE id=?",
                   (finished, outcome, json.dumps(report), run_id))


def verify_audit(db):
    # Older backups have no quarantine tables. Verification must not migrate them.
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='quarantine_body'").fetchone():
        return
    for digest, packed in db.execute("SELECT sha256,compressed FROM quarantine_body"):
        if hashlib.sha256(gzip.decompress(packed)).hexdigest() != digest:
            raise ValueError("Quarantined response hash mismatch")
