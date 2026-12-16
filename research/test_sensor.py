"""Public tests for the one-sensor replay, including transfer and information boundaries."""
import csv
import unittest
import xml.etree.ElementTree as ET

import sensor as s
import sensor_chart


def inputs(t,k,days):
    sector = s.lh.SECTORS[k]
    return [dict(init=t,station=k,sector=sector,day=day,hour=hour,valid=valid,
                 monday=8,**({"thursday":7} if day in s.FUTURE else {}))
            for day,hour,valid in s.lh.targets(t,sector) if day in days]


def sample(t,k):
    return [dict(r,n=6,mean=10) for r in inputs(t,k,s.MEASURE)]


def table(key):
    with (s.HERE/"summary"/("sensor_"+key+".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


class Sensor(unittest.TestCase):
    def test_days_equal_and_missing(self):
        rows = sample(s.TEST[0],"SAN_FELIPE")
        rows[0]["n"] = rows[1]["n"] = 5
        for r in rows[8:]:
            r["mean"] = 6
        self.assertEqual(s.offset(rows,s.MEASURE),0)
        rows[3]["n"] = 5
        self.assertIsNone(s.offset(rows,s.MEASURE))
        with self.assertRaises(ValueError):
            s.offset(rows[:-1]+[rows[0]],s.MEASURE)

    def test_only_opposite_sector_trains_slope(self):
        training = []
        for t in s.lh.TRAIN:
            for k,sector in s.lh.SECTORS.items():
                training.extend(sample(t,k))
                training.extend(dict(r,mean=6 if sector=="north" else 11,n=6)
                                for r in inputs(t,k,s.FUTURE))
        model = s.fit(training)
        self.assertEqual(model["folds"]["north"]["slope"],2)
        self.assertEqual(model["folds"]["south"]["slope"],-.5)
        with self.assertRaises(ValueError):
            s.fit(training+[dict(training[0],init=s.TEST[0])])
        k,t = "LA_PAZ",s.TEST[0]
        recent = sample(t,k)
        future = inputs(t,k,s.FUTURE)
        def result():
            return s.predict(recent,future,model)[0]
        self.assertEqual(result()["speeds"]["scaled"],6)
        self.assertEqual(result()["speeds"]["recent"],9)
        for r in recent[:3]:
            r["n"] = 5
        self.assertIsNone(result()["delta"])
        for key in ("recent","scaled"):
            self.assertEqual(result()["speeds"][key],7)
        future[0].update(n=6,mean=4)
        with self.assertRaises(ValueError):
            result()
        future[0] = inputs(t,k,s.FUTURE)[0]
        recent[0]["valid"] = t+s.CLOCK
        with self.assertRaises(ValueError):
            result()
        recent = sample(t,k)
        model["folds"]["south"]["donors"].append(k)
        with self.assertRaises(ValueError):
            result()

    def test_changes_at_origin_do_not_adjust_other_camp(self):
        a,b = "SAN_FELIPE","SANQUINTIN"
        def episode(value):
            rows = []
            for t in s.TEST:
                for k in (a,b):
                    values = dict(monday=6,thursday=6,recent=10 if k==a else value,
                                  old_recent=6,scaled=6,history=6)
                    rows.extend(dict(r,delta=2,speeds=values) for r in inputs(t,k,s.FUTURE))
            return list(s.scenarios(rows,[(a,b,100)]))
        yes,no = episode(6),episode(12)
        self.assertEqual([r["gains"]["recent"] for r in yes[:3]],[24,21,18])
        self.assertEqual([r["gains"]["recent"] for r in no[:3]],[24,21,18])
        self.assertEqual([r["gains"]["both_recent"] for r in no[:3]],[0,0,0])
        self.assertEqual([r["gains"]["thursday"] for r in no[:3]],[0,-3,-6])
        self.assertEqual(s.outcomes([dict(r,low=0,high=0,outcome="short") for r in no if r["setup"]==12],
                                    "recent")["opposing_pairs"],5)

    def test_changed_calls_cancel_shared_uncertainty(self):
        def case(old,new,lo,hi,outcome):
            return dict(init=s.TEST[0],origin="a",target="b",support=True,low=lo,high=hi,
                        calls=dict(thursday=old,recent=new),outcome=outcome)
        result = s.outcomes([case(True,True,0,30,"unclear"),case(True,False,-12,-6,"short"),
                             case(False,True,18,20,"met")],"recent")
        self.assertEqual(result["delta_low"],24/18)
        self.assertEqual(result["delta_high"],32/18)
        self.assertEqual((result["met"],result["unclear"],result["drop_short"]),(1,1,1))

    def test_public_evidence(self):
        for name,expected in (("sensor_design",s.DESIGN),("sensor_sensitivity",s.FOLLOWUP)):
            self.assertEqual(s.digest((s.HERE/(name+".md")).read_text(encoding="utf8").encode()),expected)
        travel,skill,extra = [table(t) for t in ("travel","skill","sensitivity")]
        self.assertEqual([len(travel),len(skill),len(extra)],[486,108,63])
        self.assertEqual(len({tuple(r[k] for k in ("thursday","sector","setup","method")) for r in travel}),486)
        counts = ("starts","measured","chances","calls","met","short","unclear","missed","opposing_pairs",
                  "add_met","add_short","add_unclear","drop_met","drop_short","drop_unclear")
        for r in travel:
            parts = [p for p in travel if p["method"]==r["method"] and p["setup"]==r["setup"]
                     and "all" not in (p["sector"],p["thursday"]) and r["sector"] in ("all",p["sector"])
                     and r["thursday"] in ("all",p["thursday"])]
            for k in counts:
                self.assertEqual(int(r[k]),sum(int(p[k]) for p in parts))
            self.assertEqual(int(r["calls"]),sum(int(r[k]) for k in ("met","short","unclear")))
            self.assertEqual(int(r["chances"]),int(r["met"])+int(r["missed"]))
            for key in ("delta","gain"):
                self.assertLessEqual(float(r[key+"_low"]),float(r[key+"_high"]))
        for r in extra:
            self.assertEqual(int(r["short"]),sum(int(r[k]) for k in ("loss","modest","sign_unknown")))
        main = {r["method"]:r for r in extra if r["group"]=="all"}
        self.assertEqual([main[k]["met"] for k in ("thursday","recent","scaled")],["2","6","6"])
        self.assertEqual(main["recent"]["calls"],"14")
        self.assertEqual(main["recent"]["add_met"],"5")
        self.assertEqual([r["key"] for r in extra if r["group"]=="origin"
                          and r["method"]=="recent" and int(r["add_met"])],["CABOPULMO"])
        for r in skill:
            self.assertLessEqual(int(r["complete"]),int(r["hours"]))
            if r["sector"]==r["thursday"]=="all":
                self.assertEqual((r["station_weeks"],r["hours"],r["complete"]),("25","600","584"))
        svg = sensor_chart.chart()
        self.assertEqual(ET.fromstring(svg).get("role"),"img")
        self.assertEqual(svg,(sensor_chart.ROOT/"sensor.svg").read_text(encoding="utf8"))


if __name__=="__main__":
    unittest.main()
