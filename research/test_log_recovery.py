"""Timing diagnostics and the published, synthetic recovery totals."""
import csv
from datetime import datetime
from hashlib import sha256
import unittest

import log_recovery as replay


class LogRecovery(unittest.TestCase):
    def test_paired_clocks_and_cutoff(self):
        t = datetime(2026,12,20,19,40)
        a = dict(init="2026-12-20T00:00:00Z",fetched="2026-12-20T06:10:00Z",
                 target="2026-12-20T19:00:00Z",score=80)
        b = dict(init="2026-12-20T12:00:00Z",fetched="2026-12-20T19:40:01Z",
                 target="2026-12-20T20:00:00Z",score=79.999)
        self.assertEqual(replay.compare(a,None,t),(("original_only",),0))
        self.assertEqual(replay.compare(None,a,t),(("later_only",),0))
        self.assertEqual(replay.compare(None,None,t),(("neither",),0))
        self.assertEqual(replay.compare(a,b,t),(("both","other_hour","other_run","received_after_reading"),1))
        b.update(score=100,fetched="2026-12-20T19:40:00Z")
        self.assertEqual(replay.compare(a,b,t),(("both","other_hour","other_run"),0))
        self.assertEqual(replay.compare(a,a,t),(("both",),0))

    def test_public_totals(self):
        design = (replay.HERE/"log_recovery_design.md").read_text(encoding="utf8")
        self.assertEqual(sha256(design.encode()).hexdigest(),replay.DESIGN)
        with replay.OUTPUT.open(encoding="utf8",newline="") as f:
            rows = [{k:v if k=="state" else int(v) for k,v in r.items()} for r in csv.DictReader(f)]
        self.assertEqual(len(rows),8)
        self.assertEqual(sum(r["recovered"] for r in rows),11264)
        self.assertEqual({(r["state"],r["minute"],r["delay"]) for r in rows},
                         {(s,m,d) for s in ("BC","BCS") for m in (40,45) for d in (15,90)})
        for r in rows:
            self.assertEqual(r["hours"],88)
            self.assertEqual(sum(r[k] for k in ("both","original_only","later_only","neither")),88)
            self.assertEqual(r["both"]+r["original_only"],54)
            self.assertEqual(r["paired"],r["both"]*r["camps"])
            self.assertEqual(r["recovered"],88*r["camps"])
            shifted = r["minute"]+2+r["delay"]>=60
            self.assertEqual(r["other_hour"],r["both"] if shifted else 0)
            self.assertTrue(0<=r["received_after_reading"]<=r["other_run"]<=r["other_hour"])
            self.assertTrue(0<=r["changed_band"]<=r["paired"])
            if not shifted:
                self.assertEqual(r["changed_band"],0)
