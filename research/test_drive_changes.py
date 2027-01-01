"""Portable tests using invented scores and the published totals."""
import csv
import unittest

import drive_changes as study


def camp(points, slots=()):
    return [(p,p,list(slots)) for p in points]


def summary(name):
    with (study.HERE/"summary"/(name+".csv")).open(encoding="utf8",newline="") as f:
        return [{k:int(v) if v.isdecimal() else v for k,v in row.items()} for row in csv.DictReader(f)]


class DriveChanges(unittest.TestCase):
    def test_thresholds_are_inclusive_and_misses_can_coexist(self):
        start = camp([50]*5)
        away = camp([60,60,85,85,40],[12])
        self.assertEqual(study.decision(start,away,20)["misses"],[])
        self.assertEqual(study.decision(start,away,21)["misses"],["daytime"])
        away = camp([57,57,85,85,39],[9])
        self.assertEqual(study.decision(start,away,0)["misses"],
                         ["daytime","consistency","worse-day","travel"])

    def test_each_side_and_their_combination(self):
        def pair(x,y):
            return camp([x]*5),camp([y]*5,[12,13])
        original = pair(60,83)
        for current,expected in [((68,83),"start"),((60,75),"destination"),
                                 ((68,75),"either"),((64,79),"neither")]:
            changed = pair(*current)
            self.assertTrue(study.decision(*changed,20)["misses"])
            self.assertEqual(study.sensitivity(original,changed,20),expected)

    def test_only_collapse_matching_forecast_pairs_with_identical_results(self):
        row = dict.fromkeys(("before","after","opening","latest","preview","side","no_cost"))
        row["grid"]=(1,2,3,4)
        other = dict(row,grid=(1,2,4,3))
        self.assertEqual(study.collapse([row,dict(row),other]),[row,other])
        with self.assertRaisesRegex((ValueError,AssertionError,RuntimeError),"Shared cells"):
            study.collapse([row,dict(row,no_cost=True)])

    def test_counts_preserve_exclusions_and_baselines(self):
        self.assertEqual(study.digest((study.HERE/"drive_changes_design.md").read_text(encoding="utf8").encode()),
                         study.DESIGN)
        tests = {(r["sample"],r["result"]):r for r in summary("drive_tests")}
        prior = next(r for r in summary("shared_followup") if r["group"]=="five" and r["setup"]==12)
        self.assertEqual(tests["drives","all"]["moves"],prior["full"])
        self.assertEqual(tests["drives","pass"]["moves"],prior["full_pass"])
        self.assertEqual(tests["cells","short"]["moves"],4)
        for sample in ("drives","cells"):
            total,passed,missed = [tests[sample,k] for k in ("all","pass","short")]
            self.assertEqual(total["moves"],passed["moves"]+missed["moves"])
            self.assertEqual(total["moves"],total["enough"])
            self.assertEqual(missed["pass_without_distance"],0)
            self.assertEqual(missed["base"]+missed["consistency"]+missed["loss"],missed["moves"])
        for r in summary("drive_sides"):
            self.assertEqual(r["total"],tests[r["sample"],r["result"]]["moves"])
            self.assertEqual(r["total"],r["start_only"]+r["destination_only"]+r["either"]+r["neither"])
        for r in summary("drive_signals"):
            self.assertEqual(r["total"],tests[r["sample"],r["result"]]["moves"])
            self.assertEqual(r["total"],r["available"]+r["missing"])
            self.assertLessEqual(r["both"],min(r["minimum_matched"],r["previous"]))
            self.assertLessEqual(r["minimum"]-r["minimum_matched"],r["missing"])
            self.assertEqual(r["previous"],r["total"] if r["result"]=="short" else 2)


if __name__=="__main__":
    unittest.main()
