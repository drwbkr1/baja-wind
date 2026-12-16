"""Synthetic checks for beach comparisons. No local forecast or GIS packages needed."""
import unittest

from gulf_study import independent, counts


class BeachSearch(unittest.TestCase):
    def test_direction_and_hours(self):
        origin = dict(lat=30.)
        row = dict(origin="a",start=2,end=3,direction="either")
        here = (50,50,[])
        away = (69,65,[11,14])
        daily = {"a":[away,here,here],"b":[here,away,away]}
        candidates = {"b":(dict(lat=30.3,fee_status="paid"),40)}
        self.assertEqual(independent(origin,{},daily,row)["kind"],"watch")
        expected = dict(kind="move",target="b",choices=["b"],noon=True,afternoon=True)
        self.assertEqual(independent(origin,candidates,daily,row),expected)
        daily["b"][2] = (69,65,[14])
        self.assertEqual(independent(origin,candidates,daily,row),dict(expected,afternoon=False))
        row["direction"] = "north"
        self.assertTrue(independent(origin,candidates,daily,row)["noon"])
        row["direction"] = "south"
        self.assertEqual(independent(origin,candidates,daily,row)["kind"],"stay")

    def test_paired_counts(self):
        def plan(kind,choices):
            return dict(kind=kind,choices=list(choices),target=choices[0] if kind=="move" else "a",
                        noon=kind=="move",afternoon=False)
        none = plan("watch","")
        stay = plan("stay","b")
        move = plan("move","cb")
        rows = [dict(origin="a",first=x,last=y) for x,y in
                [(none,stay),(stay,none),(stay,move),(move,stay),(move,move)]]
        sites = {k:dict(coast="Pacific",fee_status="unknown") for k in "abc"}
        result = counts(rows,"last","first",sites,dict(a=1,b=2,c=2))
        self.assertEqual(result,dict(starts=1,searches=5,choices=2,same_coast=2,points=1,
                                    watches=1,stays=2,moves=2,paid=0,uncertain=2,drives=1,noon=2,afternoon=0,
                                    comparison_added=1,comparison_lost=1,lead_changed=2,move_added=1,move_lost=1))
        self.assertEqual(counts(rows,"last",None,sites,dict(a=1,b=2,c=2))["lead_changed"],"")


if __name__=="__main__":
    unittest.main()
