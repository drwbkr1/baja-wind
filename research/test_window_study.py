"""Public checks of the date comparison without private forecasts."""
import csv
from hashlib import sha256
import unittest

import window_study as w


class Windows(unittest.TestCase):
    def test_reference_screen(self):
        sites = {k:dict(lat=29,lon=-114+i*.1,fee_status="free_reported")
                 for i,k in enumerate("abc")}
        cells = dict(a=1,b=1,c=2)
        def scores(value,hours):
            return [(value,value,list(range(9,9+hours)))]*3
        values = dict(a=scores(56,1),b=scores(99,8),c=scores(80,4))
        def check():
            return w.decision("a",sites,cells,values)
        self.assertEqual(check(),dict(kind="move",target="c",qualified=["c"]))
        values["c"] = scores(89,1)
        self.assertEqual(check()["kind"],"stay")
        sites["c"]["fee_status"] = "paid"
        self.assertEqual(check()["kind"],"watch")

    def test_repeats_do_not_create_more_origins(self):
        def choice(k):
            return dict(kind="move" if k!="a" else "stay",target=k)
        rows = [dict(week="one",weekday="tue",origin="a",early=choice(a),later=choice(b))
                for a,b in ["aa","ab","ac","ba","bb","bc"]]
        total = w.summarize(rows)[4]
        self.assertEqual(total["changed"],4)
        self.assertEqual(total["origins"],1)
        self.assertEqual(total["weeks"],1)
        self.assertEqual([total[k] for k in w.GROUPS],[1,1,2,1,1])

    def test_public_totals(self):
        design = (w.HERE/"window_design.md").read_text(encoding="utf8")
        self.assertEqual(sha256(design.encode()).hexdigest(),w.DESIGN)
        with w.REPORT.open(encoding="utf8") as handle:
            rows = list(csv.DictReader(handle))
        by_key = {(r["week"],r["opening"]):r for r in rows}
        self.assertEqual(len(rows),45)
        self.assertEqual(len(by_key),45)
        for r in rows:
            self.assertEqual(sum(int(r[k]) for k in w.GROUPS),int(r["starts"]))
            self.assertEqual(int(r["neither"]),int(r["both_stay"])+int(r["both_watch"]))
            self.assertEqual(sum(int(r[k]) for k in ("early_only","later_only","different")),int(r["changed"]))
            self.assertLessEqual(int(r["origins"]),min(int(r["changed"]),23))
            self.assertLessEqual(int(r["weeks"]),min(int(r["changed"]),8))
            parts = [s for (wk,day),s in by_key.items() if "all" not in (wk,day)
                     and r["week"] in ("all",wk) and r["opening"] in ("all",day)]
            for k in ("starts","changed","both_stay","both_watch",*w.GROUPS):
                self.assertEqual(sum(int(s[k]) for s in parts),int(r[k]))
            self.assertEqual(sum(int(s["changed"])>0 for s in parts) if r["opening"]!="all"
                             else len({s["week"] for s in parts if int(s["changed"])}),int(r["weeks"]))
        self.assertEqual([int(by_key["all","tue"][k]) for k in w.GROUPS],[161,13,7,3,0])
        self.assertEqual(by_key["all","tue"]["both_stay"],"121")
        self.assertEqual(by_key["all","all"]["changed"],"67")


if __name__=="__main__":
    unittest.main()
