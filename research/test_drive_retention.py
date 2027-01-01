"""Synthetic boundary and aggregation tests plus public figure and atlas checks."""
from datetime import datetime, timedelta
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import drive_retention as study
import retention_view as view
import sites


def row(i=0,pair=("a","b"),gain=10,passed=True,state="full",updated=6,start=1,km=40):
    r = dict(index=i,pair=pair,cells=pair,gain=gain,passed=passed,start=start,state=state,km=km)
    if state in study.OBSERVED:
        r.update(updated=updated,again=state=="full" and updated>=5)
    return r


class RetentionTests(unittest.TestCase):
    def test_arrival_excludes_three_slots_only_at_destination_on_day_one(self):
        zero = ["00000000"]*5
        self.assertEqual(study.net([zero,["11111111"]*5]),37)
        self.assertEqual(study.net([["11111111"]*5,["11111111"]*5]),-3)
        self.assertEqual(study.net([zero,["11100000","11110000",*zero[2:]]]),4)
        self.assertEqual(study.net([zero,["00010000","11110000",*zero[2:]]]),5)
        with self.assertRaises(ValueError):
            study.net([zero,["0000000"]*5])

    def test_deadline_at_the_earlier_midnight_and_daytime_start(self):
        t = datetime(2026,12,25,7)
        tick = timedelta(microseconds=1)
        self.assertEqual(study.timing(t-tick,t),"full")
        self.assertEqual(study.timing(t,t),"morning")
        self.assertEqual(study.timing(t+timedelta(hours=9),t),"morning")
        self.assertEqual(study.timing(t+timedelta(hours=9)+tick,t),"late")

    def test_quota_and_repeats_set_before_observing_updates(self):
        a = row(state="missing")
        b = row(1,updated=0)
        c = row(0,("a","c"),gain=18,passed=False,state="late")
        d = row(2,("b","c"),gain=27,passed=False)
        e = row(0,("a","e"),gain=18,passed=False,km=18)
        f = row(3,start=2)
        study.select([b,d,a,c,e,f])
        self.assertTrue(a["first"] and not b["first"] and f["first"])
        self.assertTrue(e["largest"] and not a["largest"] and not c["largest"])
        self.assertFalse(d["largest"])
        self.assertTrue(b["largest"] and f["largest"])

    def test_unobserved_bounds_and_full_test_separate_from_hour_gain(self):
        rows = [row(state=s) for s in ("late","missing","grid","end","morning")]
        rows.extend(row(updated=t) for t in (-1,0,1,4,5))
        rows[-1]["again"] = False
        result = study.summary(rows)
        self.assertEqual([result[k] for k in ("measured","retained","small","tie","loss")],[6,2,2,1,1])
        self.assertEqual([result[k] for k in ("full_retained","full_pass","lower","upper")],[1,0,2,6])
        self.assertEqual(study.summary(rows[:4])["opening_median"],"")
        self.assertEqual(study.dependence(rows)["omit_low"],"")

    def test_exact_support_and_smaller_arm_weights(self):
        cases = [row(0),row(0,passed=False),row(0,passed=False,updated=4),
                 row(1),row(1),row(1,passed=False),row(1,passed=False)]
        self.assertEqual(study.support(cases),dict(weight=3,strata=2,passed=1,other=5/6))
        unmatched = [row(1),row(0,passed=False),row(1,gain=12,passed=False),row(1,state="end",passed=False)]
        self.assertEqual(study.support(unmatched),dict(weight=0,strata=0,passed="",other=""))

    def test_published_figures_and_embedded_page_match_counts(self):
        data = view.build()
        self.assertEqual(data["passed_all"]["retained"],25)
        self.assertEqual(data["largest_all"]["retained"],24)
        self.assertEqual(data["other_all"]["retained"],81)
        self.assertEqual(data["passed_all"]["full_pass"],11)
        self.assertEqual(view.populated(),unescape(sites.research_page(view.PAGE)))
        self.assertEqual(view.OUTPUT.read_text(encoding="utf8"),view.chart())
        ElementTree.fromstring(view.chart())
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/view.PAGE.name
            self.assertEqual(sites.research_page(path),"")
            path.write_bytes(view.PAGE.read_bytes()+b" ")
            self.assertEqual(sites.research_page(path),"")
            path.write_bytes((view.HERE/"transfer_view.html").read_bytes())
            self.assertEqual(sites.research_page(path),"")

    def test_reject_inconsistent_aggregate(self):
        for key in ("small","upper","full_pass","measured","n"):
            rows = view.read("drive_retention")
            rows[0][key] = "999"
            with patch.object(view,"read",return_value=rows),self.assertRaises(ValueError):
                view.build()
