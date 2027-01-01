"""Synthetic roads and checks against the public card counts, no private inputs."""
import csv
import unittest

from card_roads import HERE, STATES, VIEWS, road, tally


def read(name):
    with (HERE/"summary"/(name+".csv")).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


class Distances(unittest.TestCase):
    def test_limit_includes_equality_and_both_approaches(self):
        at = [99000,100000]
        over = [99000,100001]
        local = road(20,95,[at,over,at,over])
        self.assertEqual(local,dict(limit=100,road="mixed",fits=[True,False]*2,warning="surface"))
        self.assertEqual(road(20,95,[over,over,at,at])["warning"],"radius")
        self.assertEqual(road(20,95,[over,over,at,over])["warning"],"both")
        self.assertEqual(road(20,95,[over]*4)["road"],"over")
        self.assertEqual(road(20,95,[at]*4)["road"],"within")

    def test_missing_and_impossible_whole_entry(self):
        over = [101000,101500]
        self.assertEqual(road(20,90,[None,None,over,over])["road"],"missing")
        self.assertEqual(road(20,90,[[0,250]]*4)["fits"],[None]*4)
        self.assertEqual(road(19.99,99.7,[over]*4)["road"],"no_entry")

    def case(self,first,others,visible):
        return dict(index=1,origin="home",kind="move",target="a",views=dict(near=visible),
                    drives=dict(a=first,**others),peers={"b"} & set(others))

    def test_pair_same_map_settings_and_count_a_start_once(self):
        over = road(20,90,[[102000,103000]]*4)
        within = road(20,90,[[95000,95400]]*4)
        missing = road(20,90,[None,None,[93000,93400],[94000,94900]])
        mixed = road(20,90,[[95000,96000],[102000,103000]]*2)
        rows = [self.case(over,dict(b=within,c=within),["a","c"]),
                self.case(over,dict(c=missing),["c"]),
                self.case(mixed,dict(c=mixed),["c"]),
                self.case(mixed,dict(c=within),["a"])]
        counts,tests = tally(rows,"near")
        self.assertEqual([counts[k] for k in ("multiple","comparable","strict","rescue","visible_rescue")],
                         [4,3,1,2,1])
        self.assertEqual(counts["shared_rescue"],1)
        self.assertEqual(counts["card_missing"],1)
        self.assertEqual(tests["local_1"],dict(paired=3,lead_over=3,other_fits=2,visible=1,shared=1))
        self.assertEqual(tests["broad_3"]["other_fits"],1)


class Results(unittest.TestCase):
    def test_every_group_matches_the_wind_cards(self):
        prior = {(r["days"],r["view"]):r for r in read("pick_fit") if r["metric"]=="daytime"}
        rows = read("card_roads")
        self.assertEqual(len(rows),len(prior))
        for r in rows:
            prev = prior[r["days"],r["view"]]
            for a,b in (("move","move"),("stay","stay"),("watch","watch"),("visible","exact"),("routes","drives")):
                self.assertEqual(r[a],prev[b])
            self.assertEqual(sum(int(r["lead_"+k]) for k in STATES),int(r["move"]))
            self.assertEqual(sum(int(r["card_"+k]) for k in STATES),int(r["alt_cards"]))

    def test_gaps_scenarios_and_issues(self):
        tests,issues = read("card_roads_tests"),read("card_roads_issues")
        self.assertEqual((len(tests),len(issues)),(36,87))
        for r in read("card_roads"):
            v = r["view"]
            self.assertIn(v,VIEWS)
            group = [s for s in tests if (s["days"],s["view"])==(r["days"],v)]
            self.assertEqual(len({s["scenario"] for s in group}),4)
            for s in group:
                self.assertEqual(s["paired"],r["comparable"])
                self.assertTrue(0<=int(s["visible"])<=int(s["other_fits"])<=int(s["lead_over"])<=int(s["paired"]))
            if r["days"]=="5":
                received = [s for s in issues if s["view"]==v and s["available"]=="1"]
                self.assertEqual(len(received),20)
                self.assertTrue(all(s["move"]=="" for s in issues if s["available"]=="0"))
                for name in ("starts","multiple","comparable","rescue","alt_cards","lead_over","lead_missing"):
                    self.assertEqual(sum(int(s[name]) for s in received),int(r[name]))
                self.assertEqual(sum(int(s["lead_over"])>0 for s in received),int(r["over_issues"]))


if __name__=="__main__":
    unittest.main()
