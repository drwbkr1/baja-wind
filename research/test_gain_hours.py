"""Synthetic hour changes and public receipt counts. No private atlas required."""
import csv
from datetime import date,datetime,timedelta
import unittest

import gain_hours as study
import gain_hours_chart as chart


def public(name):
    with (chart.ROOT/("gain_"+name+".csv")).open(encoding="utf8",newline="") as file:
        return list(csv.DictReader(file))


class GainHours(unittest.TestCase):
    def test_same_net_different_hours(self):
        a = {(0,h) for h in range(9,13)}
        b = {(0,h) for h in range(13,17)}
        r, sets = study.compare((a,b),(b,a),9)
        self.assertEqual(sets,(b,a,a,b))
        self.assertEqual(r,dict(hour=9,original=4,kept=0,new=4,gone=4,before=0,after=0,block=4))

    def test_only_first_destination_morning_is_removed(self):
        a = {(0,10),(1,10)}
        b = {(0,10),(0,12),(1,9),(1,10)}
        r, (before,lost,after,new_loss) = study.compare((a,b),(a,b),12)
        self.assertEqual(before,{(0,12),(1,9)})
        self.assertEqual(lost,{(0,10)})
        self.assertEqual((before,lost),(after,new_loss))
        self.assertEqual((r["kept"],r["before"],r["after"]),(2,1,1))
        late,_ = study.compare((a,b),(a,b),17)
        self.assertEqual(late["after"],0)

    def test_block_tie_gap_and_last_hour(self):
        self.assertEqual(study.longest(set()),(0,None,None,None))
        self.assertEqual(study.longest({(0,15),(0,16),(1,9),(1,10)}),(2,0,15,17))
        self.assertEqual(study.longest({(1,10),(1,12),(1,13)}),(2,1,12,14))

    def test_hurdle_and_stress_test(self):
        group = [dict(original=8,kept=6,new=1,gone=2,before=a,after=b,block=c)
                 for a,b,c in [(5,5,1),(8,4,4),(8,6,3),(4,7,4)]]
        r = study.metrics(group)
        self.assertEqual((r["initial_pass"],r["still_pass"],r["changed"],r["same_net"]),(3,2,2,1))
        self.assertEqual((r["single_block"],r["block_pass"],r["other"],r["other_pass"]),(2,1,1,1))

    def test_zones_and_warning(self):
        def fc(start):
            return {"init":start.isoformat()+"Z","fetched":(start+timedelta(hours=10)).isoformat()+"Z",
                    "hours":216,"data":{"a":{"speed":[0]*216,"gust":[0]*216}}}
        bc = dict(state="BC",id="a")
        bcs = dict(state="BCS",id="a")
        runs = [fc(datetime(2026,12,30,h)) for h in (0,12)]
        days = [date(2026,12,31)+timedelta(days=j) for j in range(5)]
        speeds = runs[1]["data"]["a"]["speed"]
        speeds[29] = 30*1.609344
        self.assertEqual(study.score(runs[1],bc,days[0],9),25)
        self.assertEqual(study.score(runs[1],bcs,days[0],9),100)
        self.assertFalse(study.warning(runs,(bc,bc),days,False))
        speeds[30] = speeds[29]
        self.assertTrue(study.warning(runs,(bc,bc),days,False))
        speeds[29] = speeds[30] = 0
        for i in range(29,37):
            speeds[i] = 14*1.609344
        self.assertTrue(study.warning(runs,(bc,bc),days,False))

    def test_both_public_tables_reconcile(self):
        groups = {(r["scope"],r["first_day"]):r for r in public("coverage")}
        self.assertEqual(set(groups),{(s,d) for s in ("free","beach_all") for d in ("1","2")})
        for g in groups.values():
            self.assertEqual(sum(int(g[k]) for k in ("watch","stay","moves")),int(g["searches"]))
            self.assertEqual(int(g["searches"]),32*19)
            self.assertEqual(sum(int(g[k]) for k in ("grid","missing","warning","late","comparable")),int(g["moves"]))
            self.assertEqual(int(g["full"])+int(g["remaining"]),int(g["comparable"]))
        seen = set()
        for r in public("persistence"):
            key = r["scope"],r["first_day"]
            self.assertEqual(r["comparable"],groups[key]["comparable"])
            self.assertNotIn((key,int(r["setup"])),seen)
            seen.add((key,int(r["setup"])))
            for a,b,c in (("kept","gone","original"),("single_block","other","initial_pass"),
                          ("block_pass","other_pass","still_pass")):
                self.assertEqual(int(r[a])+int(r[b]),int(r[c]))
            for a,b in zip(("same_net","changed","still_pass","initial_pass"),
                           ("changed","still_pass","initial_pass","comparable")):
                self.assertLessEqual(int(r[a]),int(r[b]))
        self.assertEqual(seen,{(key,h) for key in groups for h in study.SETUPS})
        self.assertEqual(chart.render(),chart.OUTPUT.read_text(encoding="utf8"))


if __name__=="__main__":
    unittest.main()
