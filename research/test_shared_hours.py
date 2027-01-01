"""Public checks for a retrospective decision replay. No private data or requests."""
import csv
from datetime import date, timedelta
import unittest

import shared_hours as study


def rows(name):
    with (study.HERE/"summary"/(name+".csv")).open(encoding="utf8",newline="") as stream:
        return [{k:int(v) if v.isdecimal() else v for k,v in row.items()} for row in csv.DictReader(stream)]


def wind(home,away):
    return [[(None,None,list(slots)) for slots in days] for days in (home,away)]


class Hours(unittest.TestCase):
    def test_equal_totals_can_have_no_shared_hours(self):
        now = wind([[],[]],[[9,10],[12]])
        later = wind([[],[]],[[12],[9,10]])
        result = study.assessment(now,later,9)
        self.assertTrue(result["same_net"] and result["changed"] and result["pass_next"])
        self.assertEqual((result["added"],result["kept"],result["gone"],result["new"]),(3,0,3,3))
        self.assertTrue(result["depends"])
        self.assertFalse(result["one_day"])
        self.assertEqual([x["same"] for x in study.view(["a","b"],now,later,9)["rows"]],[[],[]])

    def test_setup_does_not_remove_stay_hours_and_never_truncates_the_next_date(self):
        pair = wind([[9,11],[]],[[9,10,11,12],[9,10]])
        added,lost = study.favorable(pair,12)
        self.assertEqual(added,{(0,12),(1,9),(1,10)})
        self.assertEqual(lost,{(0,9),(0,11)})
        self.assertFalse(study.assessment(pair,pair,12)["pass_now"])
        self.assertFalse(study.assessment(pair,pair,9)["depends"])
        self.assertTrue(study.assessment(pair,pair,17)["one_day"])

    def test_overlapping_dates_and_directions(self):
        start = date(2026,12,31)
        def row(i,offset,reverse=False):
            return dict(index=i,drive=("a","b") if not reverse else ("b","a"),state="late",
                        days=[start+timedelta(days=j+offset) for j in (0,1)],preview={})
        result=study.schedule([row(0,0),row(1,0),row(2,1,True),row(3,5)])
        self.assertEqual([result[k] for k in ("moves","starts","dates","blocks","more","reverse")],
                         [4,3,5,2,3,1])

    def test_public_denominators_and_prior_studies(self):
        calendar={r["group"]:r for r in rows("shared_dates")}
        preview={(r["group"],r["setup"]):r for r in rows("shared_preview")}
        follow={(r["group"],r["setup"]):r for r in rows("shared_followup")}
        keys={(g,h) for g in study.GROUPS for h in study.SETUPS}
        self.assertEqual(set(preview),keys)
        self.assertEqual(set(follow),keys)
        self.assertEqual(set(calendar),set(study.GROUPS))
        ends={r["days"]:r for r in rows("road_ends")}
        self.assertEqual(calendar["repeated"]["moves"],rows("entrance_stays")[0]["two"])
        self.assertEqual(calendar["repeated"]["moves"]+calendar["other"]["moves"],ends[2]["moves"])
        self.assertEqual(calendar["five"]["moves"],ends[5]["moves"])
        for name,g in calendar.items():
            self.assertEqual(g["moves"],sum(g[k] for k in ("end","missing","late","grid","warning","full","remaining")))
            self.assertEqual(preview[name,9]["passes"],g["moves"])
            self.assertEqual(preview[name,9]["prior"],g["previous"])
            self.assertEqual(follow[name,9]["passes"],g["full"]+g["remaining"])
            for h in study.SETUPS:
                p,f = preview[name,h],follow[name,h]
                self.assertLessEqual(p["both"],p["prior"])
                self.assertLessEqual(p["prior"],p["passes"])
                self.assertLessEqual(p["overlap"],p["current_hours"])
                self.assertEqual(f["initial_hours"],f["kept"]+f["gone"])
                self.assertEqual(f["comparable"],g["full"]+g["remaining"])
                self.assertTrue(f["same_net_changed"]<=f["changed"]<=f["retained"]<=f["passes"]<=f["comparable"])
                self.assertTrue(f["full_pass"]<=min(f["full"],f["retained"]))
        for old in rows("gain_persistence"):
            if old["scope"]=="free" and old["first_day"]==1:
                f = follow["five",old["setup"]]
                for a,b in [("original","initial_hours"),("kept","kept"),("new","new"),("gone","gone"),
                            ("initial_pass","passes"),("still_pass","retained"),("changed","changed"),
                            ("same_net","same_net_changed")]:
                    self.assertEqual(old[a],f[b])


if __name__=="__main__":
    unittest.main()
