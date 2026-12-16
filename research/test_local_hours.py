"""Local-clock replay contracts and public results. No observations required."""
import csv
from datetime import timedelta
from hashlib import sha256
from importlib.util import find_spec
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import local_hours as m
import local_hours_chart as chart


class Hours(unittest.TestCase):
    def test_calendar(self):
        for date in m.TRAIN+m.ISSUES+m.EXTENSION:
            for region in ("north","south"):
                slots = list(m.targets(date,region))
                self.assertEqual(len(set(slots)),40)
                shift = int(region=="north" and date.month>10)
                self.assertEqual(slots[0],(1,9,date+timedelta(days=1,hours=16+shift)))
                self.assertEqual(slots[-1],(5,16,date+timedelta(days=5,hours=23+shift)))
        with self.assertRaises(ValueError):
            list(m.targets(m.TRAIN[-1]+timedelta(weeks=1),"north"))

    def test_validate_rejects_drift(self):
        t = m.EXTENSION[0]
        order = sorted(m.SECTORS)
        def response(i):
            hours = dict(time=[(t+timedelta(hours=h)).isoformat(timespec="minutes") for h in range(168)],
                         wind_speed_10m=[10]*168,wind_direction_10m=[0]*168)
            return dict(location_id=i,latitude=i,longitude=0,utc_offset_seconds=0,hourly=hours,
                        hourly_units=dict(wind_speed_10m="km/h",wind_direction_10m="°"))
        payload = [response(i) for i in range(6)]
        cells = m.prospective.digest({k:(i,0) for i,k in enumerate(order)})
        with patch.object(m.prospective,"CELLS",cells):
            self.assertEqual(set(m.validate(payload,t,order)),set(order))
            for field,value in (("latitude",9),("utc_offset_seconds",60),("location_id",3)):
                with self.assertRaises(ValueError):
                    m.validate([dict(payload[0],**{field:value}),*payload[1:]],t,order)
            for field,bad in (("time",""),("wind_speed_10m",None),("wind_direction_10m",361)):
                payload[0] = response(0)
                payload[0]["hourly"][field][-1] = bad
                with self.assertRaises(ValueError):
                    m.validate(payload,t,order)
            payload[0] = response(0)
            payload[0]["hourly_units"]["wind_speed_10m"] = "mph"
            with self.assertRaises(ValueError):
                m.validate(payload,t,order)

    def test_score_readings_individually(self):
        self.assertEqual(m.brier(dict(n=6,passed=3),.5),.25)
        self.assertEqual(m.brier(dict(n=6,passed=3),1),.5)
        with self.assertRaises(ValueError):
            m.brier(dict(n=5,passed=3),.5)

    def test_uncertain_hours(self):
        self.assertEqual(m.bounds([dict(n=5,passed=1)],[dict(n=3,passed=2)]),(0,4))
        with self.assertRaises(ValueError):
            m.bounds([], [dict(n=5,passed=6)])
        cases = [dict(prob=dict(raw=x),low=a,high=b) for x,a,b in
                 [(5,30,31),(4,30,30),(7,28,30),(6,25,29)]]
        r = m.trips(cases,"prob","raw")
        self.assertEqual((r["met"],r["missed"],r["short"],r["unresolved"]),(1,1,1,1))
        self.assertAlmostEqual(r["net_low"],83/24)
        self.assertEqual(m.trips(cases,"prob","stay")["net_high"],0)
        self.assertEqual(m.trips(cases,"prob","switch")["calls"],4)

    def test_setup_only_loses_first_day_at_destination(self):
        prob = dict.fromkeys(m.METHODS,1)
        rows = [dict(day=d,hour=h,init=i,station=k,n=6,passed=6,prob=prob,omit=prob)
                for i in m.ISSUES+m.EXTENSION for k in ("SAN_FELIPE","SANQUINTIN")
                for d in range(1,6) for h in m.HOURS]
        pairs = [("SAN_FELIPE","SANQUINTIN",100)]
        cases = list(m.travel_cases(rows,pairs))
        self.assertEqual(len(cases),30)
        for c in cases:
            lost = 9-c["setup"]
            self.assertEqual((c["prob"]["raw"],c["low"],c["high"]),(lost,lost*6,lost*6))
        with self.assertRaises(ValueError):
            list(m.travel_cases(rows[:-1],pairs))

    def test_leakage_guards(self):
        with self.assertRaises(ValueError):
            m.fit_models([dict(init=m.EXTENSION[0])])
        for key in ("passed","y","mean","n"):
            with self.assertRaises(ValueError):
                m.forecast([dict(init=m.ISSUES[1],**{key:0})],{})


@unittest.skipUnless(find_spec("numpy"),"NumPy required for training")
class Training(unittest.TestCase):
    def test_fraction_matches_six_binary_rows(self):
        sample = [dict(x=dict(speed=i,fixed=5),y=(6-i)/6) for i in range(7)]
        full = [dict(x=s["x"],y=int(j<6-i)) for i,s in enumerate(sample) for j in range(6)]
        a,b = [m.logistic(g,("speed","fixed")) for g in (sample,full)]
        self.assertLess(a["slope"]["speed"],0)
        self.assertEqual(a["slope"]["fixed"],0)
        self.assertAlmostEqual(m.predict(a,sample[3]["x"]),.5)
        for row in sample:
            self.assertAlmostEqual(m.predict(a,row["x"]),m.predict(b,row["x"]),places=10)

    def test_holdout_cannot_change_transfer_model(self):
        rows = []
        for k,region in m.SECTORS.items():
            for h in m.HOURS:
                for i in range(10):
                    x = dict.fromkeys(m.FEATURES["geography"]+m.FEATURES["reverse"],0)
                    x.update(speed=i,day=i%5+1)
                    x[f"local{h}"] = 1
                    rows.append(dict(station=k,sector=region,hour=h,speed=i,mean=i+1,
                                     n=6,y=(i%6)/6,init=m.TRAIN[0],x=x))
        fit = m.fit_models(rows)
        no_cabo = m.fit_models(rows,omit=True)
        self.assertEqual(no_cabo["folds"]["south"],fit["folds"]["south"])
        self.assertEqual(no_cabo["folds"]["north"]["n"],160)
        for r in rows:
            if r["sector"]=="north":
                r.update(y=1-r["y"],mean=r["mean"]+4)
        changed = m.fit_models(rows)
        self.assertEqual(fit["folds"]["north"],changed["folds"]["north"])
        self.assertNotEqual(fit["local"]["SAN_FELIPE"],changed["local"]["SAN_FELIPE"])


class Published(unittest.TestCase):
    def test_design_and_chart(self):
        design = (m.HERE/"local_hours_design.md").read_text(encoding="utf8")
        self.assertEqual(sha256(design.encode()).hexdigest(),m.DESIGN)
        saved = (chart.SUMMARY/"local_hours.svg").read_text(encoding="utf8")
        self.assertEqual(saved,chart.chart())
        self.assertEqual(ET.fromstring(saved).get("role"),"img")

    def test_totals(self):
        for key,expected in (("skill",504),("travel",924)):
            with (chart.SUMMARY/f"local_hours_{key}.csv").open(encoding="utf8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows),expected)
            keys = ("period","sector","donors","method","window" if key=="skill" else "setup")
            groups = {}
            for r in rows:
                group = groups.setdefault(tuple(r[k] for k in keys),{})
                self.assertNotIn(r["issue"],group)
                group[r["issue"]] = r
                if key=="travel":
                    self.assertEqual(int(r["met"])+int(r["missed"]),int(r["opportunities"]))
                    self.assertEqual(sum(int(r[k]) for k in ("met","short","unresolved")),int(r["calls"]))
                    self.assertLessEqual(float(r["net_low"]),float(r["net_high"]))
            for group in groups.values():
                total = group.pop("all")
                self.assertEqual(len(group),2 if total["period"]=="extension" else 3)
                fields = (("scheduled","complete","missing_reports") if key=="skill" else
                          ("starts","bounded","calls","met","short","unresolved","missed"))
                for field in fields:
                    self.assertEqual(int(total[field]),sum(int(r[field]) for r in group.values()))
                weight = "complete" if key=="skill" else "starts"
                for field in (("forecast","observed","brier") if key=="skill" else ("net_low","net_high")):
                    pooled = sum(float(r[field])*int(r[weight]) for r in group.values())/int(total[weight])
                    self.assertAlmostEqual(pooled,float(total[field]),delta=1.01e-6)

    def test_main_comparison(self):
        scores = chart.read("skill")
        self.assertEqual(set(scores),set(m.METHODS))
        self.assertEqual(min(scores,key=lambda k:float(scores[k]["brier"])),"clock")
        self.assertGreater(float(scores["geography"]["brier"]),float(scores["direction"]["brier"]))
        travel = chart.read("travel")
        self.assertEqual([int(travel[m]["met"]) for m in ("switch","clock","raw","local_offset")],[4,0,3,4])


if __name__=="__main__":
    unittest.main()
