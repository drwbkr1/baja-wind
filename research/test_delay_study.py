"""Public regression tests for the one-missed-check replay."""
import csv
import unittest

import delay_study as study


class MissedOpening(unittest.TestCase):
    def test_first_new_window_and_strict_notice(self):
        def pair(i,h):
            return dict(i=i,type="consecutive",hours=[h*study.H,(h+1)*study.H])

        saved = dict(first=pair(1,46),init=0,later=[{"i":2},{"i":3}])
        for i,h,expected in [(2,46,"same"),(2,45,"overlap"),(2,47,"overlap"),(2,48,"different"),
                             (3,46,"at_or_after"),(4,59,"at_or_after")]:
            self.assertEqual(study.outcome(dict(saved,resumed=pair(i,h))),expected)
        self.assertEqual(study.outcome(saved),"none")
        self.assertEqual(study.outcome(dict(saved,later=[])),"censored")
        self.assertEqual(study.outcome({}),"quiet")

    def test_public_table_matches_regular_panel_and_is_additive(self):
        with study.REPORT.open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        with (study.REPORT.parent/"warning_plans.csv").open(encoding="utf-8") as f:
            baseline = {(r["days"],r["week"]):r for r in csv.DictReader(f)}
        self.assertEqual(len(rows),18)
        self.assertEqual({(r["days"],r["week"]) for r in rows}, set(baseline))
        for row in rows:
            ref = baseline[row["days"],row["week"]]
            for key,old in [("plans","plans"),("warned","warned"),("followup","later"),
                            ("followup_cells","later_cells"),("censored","last")]:
                self.assertEqual(row[key],ref[old])
            n = {k:int(v) for k,v in row.items() if k not in ("days","week")}
            self.assertEqual(n["early"],n["same"]+n["overlap"]+n["different"])
            self.assertEqual(n["followup"],n["early"]+n["none"]+n["at_or_after"])
            self.assertLessEqual(n["next_check"],n["followup"]-n["none"])
            self.assertLessEqual(n["early_cells"],min(n["early"],n["followup_cells"]))
            self.assertLessEqual(n["early"],n["original_early"])
            if row["week"]=="all":
                part = [r for r in rows if r["days"]==row["days"] and r["week"]!="all"]
                self.assertEqual(len(part),8)
                for key in n:
                    self.assertEqual(n[key],sum(int(r[key]) for r in part))
