"""Public synthetic checks for the independent offer replay."""
import csv
from pathlib import Path
import unittest

from offer_study import compare, summarize


class OfferReplayTests(unittest.TestCase):
    def test_arrival_spends_only_day_one_slots_before_setup(self):
        here = [(45,50,[9,10,11,12])]*2
        away = [(80,79,[9,12,14,15,16]),(80,79,[9,10,11,12,13,14])]
        result = compare(here,away,25)
        self.assertEqual(result["hours"],3)
        self.assertTrue(result["wind"])
        self.assertEqual(result["lost_noon"],1)
        self.assertTrue(result["noon"])
        self.assertEqual(result["lost_afternoon"],3)
        self.assertFalse(result["afternoon"])

    def test_better_wind_can_fail_on_distance_or_consistency(self):
        here = [(50,55,[9])]*3
        away = [(70,70,[9,10,11])]*3
        self.assertTrue(compare(here,away,100)["wind"])
        self.assertFalse(compare(here,away,101)["wind"])
        away[0] = (97,92,[9,10,11,12])
        away[1:] = [(59,60,[9,10,11])]*2
        self.assertFalse(compare(here,away,25)["wind"])

    def test_missing_offer_stays_out_of_paired_results(self):
        lead = dict(id="b",across=False,change="free",wind=True,noon=True,afternoon=False,
                    lost_noon=0,lost_afternoon=2)
        row = dict(start=1,end=5,origin="a",watch=True,local=lead)
        counts = list(summarize([row]))
        self.assertEqual(len(counts),6)
        for r in counts:
            self.assertEqual((r["no_wider"],r["no_local"],r["unpaired"]),(1,0,1))
            self.assertEqual(r["neither"]+r["local_only"]+r["local_only_starts"],0)

    def test_published_breakdown(self):
        with (Path(__file__).parent/"summary"/"offers.csv").open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len({(r["sample"],r["setup"]) for r in rows}),6)
        for r in rows:
            n = {k:int(v) for k,v in r.items() if k not in ("sample","setup")}
            self.assertEqual(n["empty"],sum(n[k] for k in
                ("wider_only","local_only","both","neither","unpaired")))
            self.assertLessEqual(n["local_only_starts"],n["local_only"])
            self.assertLessEqual(n["unique_drives"],n["wind_leads"])
            self.assertLessEqual(n["leads_losing_hours"],n["wind_leads"])
            self.assertLessEqual(n["wider_only"]+n["local_only"]+2*n["both"],n["wind_leads"])
