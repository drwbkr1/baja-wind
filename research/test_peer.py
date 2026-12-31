"""Synthetic profiles and public counts only. No campsite files are needed."""
import csv
import unittest

import peer


class TestPeer(unittest.TestCase):
    def test_both_thresholds_are_inclusive_and_reversing_reverses_order(self):
        for n in (12,60,120):
            a,b = n*3//4,n//4
            self.assertEqual(peer.contrast(a,b,n),1)
            self.assertEqual(peer.contrast(b,a,n),-1)
            self.assertEqual(peer.contrast(a-1,b,n),0)
            self.assertEqual(peer.contrast(a,b+1,n),0)
            with self.assertRaises(ValueError):
                peer.contrast(a,-1,n)

    def test_length_sector_boundary_and_opposite_side(self):
        rays = [["3333"+"0"*36]*16,["0000"+"3"*36]*16]
        counts = [[120]*16,[0]*16]
        r = peer.sector_row(rays,counts,348.75)
        self.assertEqual((r["sector"],r["first"],r["five"],r["global_side"]),(0,1,-1,-1))
        self.assertTrue(r["split"])
        self.assertFalse(r["both"])
        counts.reverse()
        r = peer.sector_row(rays,counts,11.25)
        self.assertEqual((r["sector"],r["both"],r["split"]),(1,-1,False))
        self.assertEqual(peer.sector_row(rays,counts,360)["sector"],0)

    def test_same_mean_is_not_the_same_forecast_and_calm_winds_are_separate(self):
        a,b = [dict(id=k,state="BC",precision="area") for k in ("a","b")]
        def cell():
            return dict(speed=[7]*216,direction=[270]*216,gust=[10]*216)
        data = dict(a=cell(),b=cell())
        layers = dict(upwind={},upwindPair={})
        for k,n in [("a",3),("b",0)]:
            layers["upwind"][k]=dict(pin=dict(land=True,rays=[str(n)*40]*16))
            layers["upwindPair"][k]=dict(pinCounts=[n*40]*16,localLand=True)
        def trial():
            return peer.evaluate(a,b,dict(data=data),layers)
        for grid in data.values():
            grid["speed"][41]=0
            grid["direction"][42]=None
        r = peer.summary("day",[trial()["hours"]])
        self.assertEqual((r["total"],r["used"],r["both"],r["first_and_both"]),(40,38,38,38))
        data["b"]["gust"][32]=11
        data["b"]["gust"][33]=9
        self.assertFalse(trial()["exact"])
        data["b"]=data["a"]
        b["state"]="BCS"
        self.assertFalse(trial()["exact"])

    def test_steps_and_group_totals(self):
        self.assertEqual([peer.interpolated(h) for h in [89,90,91,92,93,144,145,147,150]],
                         [False,False,True,True,False,False,True,True,False])
        with (peer.HERE/"summary"/"peer_water.csv").open(encoding="utf8") as f:
            rows = {r["group"]:{k:int(v) for k,v in r.items() if k!="group"} for r in csv.DictReader(f)}
        for r in rows.values():
            self.assertEqual(r["used"],r["both"]+r["disagree"]+r["neither"])
            self.assertLessEqual(r["first_and_both"],min(r["first"],r["both"]))
        for k in ("total","used","first","five","ten","osm","both","disagree","neither","first_and_both"):
            self.assertEqual(rows["daytime"][k],rows["model_step"][k]+rows["between"][k])
        self.assertEqual(rows["daytime"]["total"],40*rows["daytime"]["pairs"])
        self.assertEqual(rows["sectors"]["total"],16*rows["sectors"]["pairs"])
