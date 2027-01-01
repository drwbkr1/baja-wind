"""Portable tests for the daily transfer design, summaries and offline page."""
from datetime import timedelta
from hashlib import sha256
from html import unescape
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree

import daily_transfer as d
import sites
import transfer_view as page


def demo():
    for k,sector in d.lh.SECTORS.items():
        for init in d.lh.TRAIN:
            for day in range(6):
                for hour in d.lh.HOURS:
                    speed = day+hour
                    x = dict.fromkeys(d.FEATURES["both"],0)
                    x.update(day=day,speed=speed,reverse_hill=0,reverse_sea=0)
                    x["local"+str(hour)] = 1
                    yield dict(station=k,sector=sector,init=init,day=day,hour=hour,n=6,mean=speed-1,
                               valid=init+timedelta(days=day,hours=hour+7),speed=speed,x=x)


class DailyTransfer(unittest.TestCase):
    def test_boundary(self):
        rows = [r for r in demo() if r["sector"]=="south"]
        for extra in (rows[0],dict(rows[0],init=d.two.TEST[0]),
                      dict(rows[0],valid=rows[0]["valid"]+timedelta(hours=1))):
            with self.assertRaises(ValueError):
                d.fit(rows+[extra],"north",0)
        with self.assertRaises(ValueError):
            d.fit([r for r in rows if r["hour"]!=11],"north",0)
        with self.assertRaises(ValueError):
            d.fit(rows,"south",0,rows[0]["station"])
        with self.assertRaisesRegex(ValueError,"label"):
            from unittest.mock import patch
            with patch.object(d,"fit",return_value={"donors":[]}):
                d.forecasts([dict(rows[0],init=d.two.TEST[0],day=1)],"monday",{},[])

    @unittest.skipUnless(find_spec("numpy"),"NumPy needed to fit the private model")
    def test_no_target_information_or_future_leads(self):
        rows = list(demo())
        for sector in ("north","south"):
            for start in (0,1):
                fit = d.fit(rows,sector,start)
                self.assertEqual((fit["n"],fit["minimum"]),(480,20))
                for k in fit["donors"]:
                    self.assertNotEqual(d.lh.SECTORS[k],sector)
                omit = fit["donors"][0]
                baseline = d.fit(rows,sector,start,omit)
                poisoned = [dict(r,mean=999,x={}) if (r["sector"]==sector or r["station"]==omit or
                            r["day"] not in range(start,start+5)) else r for r in rows]
                self.assertEqual(d.fit(poisoned,sector,start,omit),baseline)
                self.assertEqual(baseline["n"],320)
                call = d.predict(fit,dict(rows[0]["x"],speed=0,sea=1))
                self.assertTrue(d.outside_geo(call))
                self.assertEqual(set(call["values"].values()),{0})
                self.assertEqual(fit["models"]["both"]["coef"]["hill"],0)

    def test_paired_ties_reversals_and_unanimity(self):
        self.assertTrue(d.unanimous([2,1,3,4]))
        self.assertFalse(d.unanimous([-1,-2,0,-1]))
        self.assertFalse(d.unanimous([0]*4))
        self.assertFalse(d.outside_geo({"outside":["speed","day"]}))
        def trial(obs,method):
            return dict(observations={"main":{"gap":obs}},scores={"october":-1},
                        gaps=[dict(raw=2,direction=-2,both=method)])
        result = d.performance([trial(3,2),trial(-3,2),trial(-1,0),trial(None,2)],"both")
        self.assertEqual((result["possible"],result["n"],result["hit"],result["tie"]),(4,3,1,1))
        self.assertEqual((result["found"],result["usual"],result["false_alarm"],result["adverse"]),(1,2,1,1))
        self.assertEqual(result["excess"],3.5/3)

    def test_coherent_public_splits(self):
        rows = page.read("daily_transfer")
        index = {(r["issue"],r["view"],r["rule"],r["method"]):r for r in rows}
        self.assertEqual(len(index),len(rows))
        for r in rows:
            self.assertEqual(int(r["n"]),sum(int(r[k]) for k in ("hit","wrong","tie")))
            for ref in ("raw","direction"):
                base = index[r["issue"],r["view"],r["rule"],ref]
                self.assertEqual(int(r["hit"]),int(base["hit"])+int(r["fix_"+ref])-int(r["lose_"+ref]))
        for issue in d.START:
            for m in d.METHODS:
                for keys in (("inside","outside"),("sector_north","sector_south"),
                             ("group_agree","group_switch","group_tie"),tuple("pair_"+str(i) for i in range(1,5)),
                             tuple("week_"+str(i) for i in range(1,6))):
                    for metric in ("possible","n","hit","adverse","found","false_alarm"):
                        self.assertEqual(int(index[issue,"all","main",m][metric]),
                            sum(int(index[issue,key,"main",m][metric]) for key in keys))
        for r in page.read("transfer_support"):
            self.assertTrue(0<=int(r["geo"])<=int(r["any_range"])<=600)
            self.assertEqual(int(r["donors"]),2 if int(r["omitted"]) else 3)
            self.assertGreaterEqual(int(r["min_hour"]),10)
        for issue in d.START:
            for m in d.STABILITY:
                match = [r for r in page.read("transfer_stability") if
                         (r["issue"],r["method"],r["sector"])==(issue,m,"all")]
                self.assertEqual(len(match),2)
                for metric in ("n","hit","adverse"):
                    self.assertEqual(sum(int(r[metric]) for r in match),int(index[issue,"all","main",m][metric]))

    def test_offline_article_and_chart(self):
        design = (d.HERE/"daily_transfer_design.md").read_text(encoding="utf8")
        self.assertEqual(sha256(design.encode()).hexdigest(),d.DESIGN)
        self.assertEqual(page.PAGE.read_text(encoding="utf8"),page.populated())
        self.assertEqual(page.OUTPUT.read_text(encoding="utf8"),page.chart())
        ElementTree.fromstring(page.chart())
        encoded = sites.research_page(page.PAGE)
        self.assertEqual(unescape(encoded),page.populated())
        self.assertNotIn("<",encoded)
        self.assertNotIn('"',encoded)
        data = page.build()["tuesday"]["all"]
        self.assertEqual((data["hours"],data["n"]),(1180,96))
        self.assertEqual([data["methods"][k]["hit"] for k in ("raw","clock","direction","both")],[58,58,56,56])

    def test_unavailable_article(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"example.html"
            self.assertEqual(sites.research_page(path),"")
            for bad in (b"\xff",b"<script>void 0</script>",page.PAGE.read_bytes()+b" "):
                path.write_bytes(bad)
                self.assertEqual(sites.research_page(path),"")
