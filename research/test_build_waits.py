"""Public and synthetic tests for late departure updates."""
import csv
from datetime import datetime, timedelta
import unittest

import atlas_output
import build_waits as waits


class Departure(unittest.TestCase):
    def setUp(self):
        self.old = "2026-12-21T12:00:00Z"
        self.new = "2026-12-22T00:00:00Z"
        self.row = dict(at="2026-12-22T03:00:00Z",now="2026-12-22T17:30:00Z",hour=10,
                        saved=self.old,morning=self.new,warning=False,scope="free",
                        origin="start",target="end",change=dict(remaining=7,updated=4,revision=-3))
        self.files = [None,dict(init=self.old,fetched="2026-12-21T20:00:00Z"),
                      dict(init=self.new,fetched="2026-12-22T17:29:30Z")]
        self.done = {self.old:datetime(2026,12,21,20,0,1),self.new:datetime(2026,12,22,17,29,31,593000)}

    def test_equality_and_one_millisecond_late(self):
        def classify(ms,**kw):
            return waits.classify(dict(self.row,**kw),self.files,self.done,timedelta(milliseconds=ms))
        self.assertEqual(classify(28407),("checked",False,None))
        self.assertEqual(classify(28408),("delayed",False,-3))
        self.assertEqual(classify(28407,warning=True),("warning",False,None))
        self.assertEqual(classify(28408,warning=True),("delayed",False,None))
        self.assertEqual(classify(0,morning=None),("no_update",False,None))
        self.assertEqual(classify(0,morning=self.old),("no_update",False,None))
        self.done[self.old] = datetime(2026,12,22,3)
        self.assertEqual(classify(1,morning=None),("lost_evening",False,None))

    def test_available_older_build_expires(self):
        self.files[2]["fetched"] = "2026-12-22T11:59:30Z"
        self.done[self.new] = datetime(2026,12,22,11,59,56)
        def prior(clock):
            return waits.classify(dict(self.row,now="2026-12-22T"+clock+"Z"),
                                  self.files,self.done,timedelta(seconds=5))[1]
        self.assertTrue(prior("11:59:59"))
        self.assertFalse(prior("12:00:00"))

    def test_only_count_lost_advantage_when_up_to_date_at_baseline(self):
        first,empty = waits.inspect_losses([self.row],self.files,self.done)
        self.assertEqual(first,dict(scope="free",issues=1,checked=1,largest_drop=3,below=1,at_five=0))
        self.assertIsNone(empty["largest_drop"])
        self.done[self.new] += timedelta(seconds=30)
        self.assertEqual(next(waits.inspect_losses([self.row],self.files,self.done))["checked"],0)

    def test_published_counts_and_design(self):
        body = (waits.HERE/"build_waits_design.md").read_text(encoding="utf8")
        self.assertEqual(waits.digest(body.encode()),waits.DESIGN)
        with waits.SUMMARY.open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows),28)
        self.assertEqual(2*sum(atlas_output.WAITS)*1000,5000)
        for label in ("08:00","10:30"):
            for scope in ("free","all"):
                subset = [r for r in rows if r["at"]==label and r["scope"]==scope]
                self.assertEqual(tuple(int(r["extra_ms"]) for r in subset),waits.DELAYS_MS)
                for row in subset:
                    def total(*names):
                        return sum(int(row[k]) for k in names)
                    self.assertEqual(total("lost_evening","no_update","delayed","warning","checked"),total("moves"))
                    self.assertEqual(total("hidden_up","hidden_down","hidden_same","hidden_review"),total("delayed"))
                    for field in ("routes","issues"):
                        self.assertLessEqual(total(field),total("checked"))
                    self.assertLessEqual(total("older_usable"),total("delayed"))
                    expected = int(label=="10:30" and total("extra_ms")>28407)*(4 if scope=="free" else 5)
                    self.assertEqual(total("delayed"),expected)
                    self.assertEqual(total("hidden_down"),expected)
                    self.assertEqual(total("older_usable"),0)
