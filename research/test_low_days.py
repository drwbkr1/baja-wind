"""Check the five-day replay without any private forecast inputs."""
import csv
from datetime import datetime
from unittest import TestCase

import low_days as low


START = datetime(2026,12,22,16)


def issue(hour=0):
    def grid():
        return dict(lat=0,lon=0,speed=[9.01*1.609344]*216,
                    gust=[12*1.609344]*216,direction=[270]*216)
    return dict(init=f"2026-12-21T{hour:02}:00:00Z",hours=216,
                fetched=f"2026-12-21T{hour+6:02}:00:00Z",data={"a":grid(),"b":grid()})


def choice(key="a"):
    return dict(scope="beach",first=key,cell=(0,0),start=START.isoformat(),i=0)


class LowDays(TestCase):
    def test_raw_scores_and_peak(self):
        original=issue()
        g=original["data"]["a"]
        for j in (41,44):
            g["gust"][j]=31*1.609344
        g["gust"][48]=54*1.609344
        before=low.samples(original,"a",START)
        self.assertEqual(before["peak"],41)
        self.assertAlmostEqual(before["maximum"],79.95)
        g["speed"][47]=9*1.609344
        self.assertEqual(low.samples(original,"a",START)["maximum"],80)
        for bad in [START.replace(minute=1),START+8*low.DAY]:
            with self.assertRaisesRegex(ValueError,"Wrong target"):
                low.samples(original,"a",bad)

    def test_no_skipping_unavailable_issues_or_late_receipts(self):
        a,b=issue(),issue(12)
        status=lambda runs:low.next_status(runs,0,START)
        self.assertEqual(status([a]),"outside")
        self.assertEqual(status([a,None,b]),"missing")
        self.assertEqual(status([a,b]),"timely")
        for fetched,expected in [(a["fetched"],"disordered"),("2026-12-22T16:00:00Z","late"),
                                 ("2026-12-22T15:59:59Z","timely")]:
            self.assertEqual(status([a,dict(b,fetched=fetched)]),expected)
        with self.assertRaisesRegex(ValueError,"Wrong adjacent"):
            status([a,issue(6)])

    def test_aliases_share_forecast_but_conflicting_samples_fail(self):
        a,b=issue(),issue(12)
        cases=[choice(),choice(),choice("b")]
        for g in b["data"].values():
            g["speed"][28]=0
        rows=low.follow([a,b],cases,"beach")
        self.assertEqual(len(rows),5)
        self.assertEqual(rows[0]["next_max"],100)
        self.assertEqual(low.outcomes("beach","near",rows)["next_flag"],4)
        b["data"]["b"]["direction"][28]=240
        with self.assertRaisesRegex(ValueError,"Conflicting duplicate"):
            low.follow([a,b],cases,"beach")
        with self.assertRaisesRegex(ValueError,"Conflicting duplicate"):
            low.follow([a,b],cases[::-1],"beach")

    def test_point_change_and_split_at_target_morning(self):
        a,b=issue(),issue(12)
        b["fetched"]="2026-12-23T16:00:00Z"
        b["data"]["a"]["lat"]=0.2
        rows=low.follow([a,b],[choice()],"beach")
        self.assertEqual([r["status"] for r in rows],["late"]*2+["changed"]*3)
        self.assertTrue(all(r["next_max"] is None for r in rows))

    def test_displayed_vs_unrounded_and_empty_search(self):
        rows=[dict(choice(),mean=79.9,score=80,low=[[2,65],[5,140]]),
              dict(choice(),mean=80,score=80,low=[[1,45]]),choice(None)]
        counts=low.totals(rows,"beach")
        self.assertEqual([counts[k] for k in ("empty","leaders","display80_flag","raw80_flag",
                                               "first_later","multiple","points")],[1,2,2,1,1,1,1])

    def test_group_boundaries(self):
        rows=[dict(i=0,cell=(0,0),maximum=x,status="timely",next_max=80)
              for x in (74.999,75,79.999,80)]
        for group,n in [("flag",3),("near",2),("below75",1),("clear",1)]:
            out=low.outcomes("beach",group,rows)
            self.assertEqual((out["distinct"],out["next_flag"]),(n,0))

    def test_public_totals_exhaustive(self):
        def read(name):
            with (low.HERE/"summary"/name).open(encoding="utf8",newline="") as f:
                return [{k:v if k in ("scope","initial") else int(v) for k,v in row.items()}
                        for row in csv.DictReader(f)]
        searches=read("low_days.csv")
        comparisons=read("low_days_follow.csv")
        self.assertEqual([r["scope"] for r in searches],list(low.SCOPES))
        for r in searches:
            self.assertEqual(r["searches"],32*18)
            self.assertEqual(r["empty"]+r["leaders"],r["searches"])
            self.assertTrue(r["raw80_flag"]<=r["display80_flag"]<=r["display80"]<=r["leaders"])
            by={s["initial"]:s for s in comparisons if s["scope"]==r["scope"]}
            self.assertEqual(set(by),{"flag","below75","near","clear"})
            keys=["outside","missing","late","disordered","changed","timely"]
            for s in by.values():
                self.assertEqual(sum(s[k] for k in keys),s["distinct"])
                self.assertLessEqual(s["next_flag"],s["timely"])
            for k in keys+["distinct","next_flag"]:
                self.assertEqual(by["flag"][k],by["below75"][k]+by["near"][k])
