"""Independent scans of artificial IFS series and aggregate replay checks."""
import csv
from datetime import datetime
from pathlib import Path
import unittest

import warning_study as study
import warning_chart


def weather():
    return {"speed":[5*1.609344]*216, "gust":[15*1.609344]*216}


def change(grid, update, leads, mph=25):
    for h in leads:
        grid["speed"][h-12*update] = mph*1.609344
        grid["gust"][h-12*update] = max(mph,15)*1.609344
    return grid


class WindReview(unittest.TestCase):
    def test_schedule_extends_each_week_to_saturday_afternoon(self):
        times = study.extra(datetime(2026,10,5))
        self.assertEqual([(t.weekday(),t.hour) for t in times],[(4,0),(4,12),(5,0),(5,12)])

    def test_continuing_severe_wind_and_midnight(self):
        fresh = change(weather(), 1, [54,55,56])
        windows, pairs = study.independently_scan(weather(),fresh,7,3,1)
        self.assertEqual([w["leads"] for w in windows], [[54,55],[55,56]])
        self.assertEqual(pairs[54], (100,15))
        self.assertEqual((min(pairs),max(pairs)),(31,95))

    def test_current_hour_counts_and_three_samples_needed(self):
        # At lead 94 the northern winter clock leaves three daytime hours, the southern two.
        fresh = change(weather(),7,[93,94,95,96],15)
        windows, pairs = study.independently_scan(weather(), fresh, 8, 3, 7)
        self.assertEqual(list(pairs), [94,95,96])
        self.assertEqual(windows[0]["leads"],[94,95,96])
        self.assertEqual(study.independently_scan(weather(), fresh, 7, 3, 7)[0],[])
        self.assertEqual(study.independently_scan(weather(), fresh, 7, 3, 7)[1].keys(),{94,95})

    def test_scores_and_thresholds(self):
        self.assertFalse(study.drop(80,60,"daytime"))
        self.assertFalse(study.drop(70,40,"consecutive"))
        self.assertTrue(study.drop(79,59,"daytime"))
        self.assertTrue(study.drop(69,39,"consecutive"))
        with self.assertRaises(ValueError):
            study.score(weather(),-1)

    def test_same_plan_multiple_checks_same_point_multiple_origins(self):
        later = [dict(status="partial",more={},overlap=True), dict(status="below",more={},overlap=True),
                 dict(status="elapsed",more={},overlap=False)]
        rows = [dict(init=0, days=5, cell="same",origin=k,first={},later=later) for k in ("a","b")]
        rows.append(dict(init=0,days=5,cell="second",origin="c",first={},later=[]))
        rows.append(dict(init=0,days=5,cell="third",origin="d",later=[]))
        results = study.summarize(rows)
        p = results["plans"][0]
        self.assertEqual((p["plans"],p["warned"],p["later"],p["last"]),(4,3,2,1))
        self.assertEqual((p["all_additional"],p["all_additional_cells"]),(2,1))
        self.assertEqual(p["next_opportunity"],0)
        self.assertEqual(sum(r["additional"] for r in results["checks"]
                             if r["week"]=="all" and r["followup"]=="all"),6)

    def test_private_inputs_not_needed_for_design(self):
        source = Path(__file__).with_name("warning_design.md")
        self.assertEqual(study.digest(source.read_text(encoding="utf-8").encode()),study.DESIGN)

    def test_public_counts_reconcile_with_the_weeks(self):
        for key in ("plans","checks"):
            with (warning_chart.ROOT/f"warning_{key}.csv").open(encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows),18 if key=="plans" else 144)
            group_keys = ("days",) if key=="plans" else ("days","followup","original")
            for overall in (r for r in rows if r["week"]=="all"):
                weekly = [r for r in rows if r["week"]!="all" and all(r[k]==overall[k] for k in group_keys)]
                self.assertEqual(len({r["week"] for r in weekly}),8)
                for col in overall.keys()-set(group_keys)-{"week"}:
                    self.assertEqual(int(overall[col]),sum(int(r[col]) for r in weekly))
                if key == "plans":
                    self.assertEqual(int(overall["plans"]),184)
                    self.assertEqual(int(overall["warned"]),int(overall["later"])+int(overall["last"]))
                    for period in ("next","all"):
                        extra = int(overall[period+"_additional"])
                        self.assertLessEqual(int(overall[period+"_additional_cells"]),extra)
                        self.assertLessEqual(extra,int(overall[period+"_opportunity"]))
                        self.assertLessEqual(int(overall[period+"_opportunity"]),int(overall["later"]))
                else:
                    self.assertEqual(int(overall["additional"]),int(overall["overlap"])+int(overall["disjoint"]))
                    self.assertLessEqual(int(overall["additional"]),int(overall["checks"]))

    def test_figure_matches_public_example(self):
        with (warning_chart.ROOT/"warning_example.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([(r["phase"],r["start_local"]) for r in rows if r["qualifying_hours"]=="2"],
                         [("warning","2"),("later","4")])
        self.assertEqual(warning_chart.figure(),(warning_chart.ROOT/"warning.svg").read_text(encoding="utf-8"))

    def test_followup_uses_unique_plans_and_the_same_local_cutoff(self):
        with (warning_chart.ROOT/"warning_context.csv").open(encoding="utf-8") as f:
            total,*groups = list(csv.DictReader(f))
        with (warning_chart.ROOT/"warning_plans.csv").open(encoding="utf-8") as f:
            [full] = [r for r in csv.DictReader(f) if r["week"]=="all" and r["days"]=="5"]
        self.assertEqual({r["kind"] for r in groups},{"stay","watch","move"})
        for k in total.keys()-{"days","kind"}:
            self.assertEqual(int(total[k]),sum(int(r[k]) for r in groups))
        for k in ("plans","warned","opportunity","additional"):
            self.assertEqual(total[k],full[k if k in full else "all_"+k])
        for r in groups:
            self.assertEqual(int(r["warned"]),sum(int(r[k]) for k in ("through_cutoff","after_cutoff","straddles")))
            self.assertLessEqual(int(r["elapsed"]),int(r["disjoint"]))
            self.assertLessEqual(int(r["disjoint"]),int(r["additional"]))
