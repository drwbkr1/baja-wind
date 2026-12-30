"""Synthetic tests for local wind picks and drive outcomes."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from pick_distance import cards, classify, decisions, reconcile, tally


class LocalWind(TestCase):
    def test_displayed_tie_prefers_beach_then_free_then_exact_and_deduplicates(self):
        def site(fee, beach, exact):
            return dict(fee_status=fee,shore="beach" if beach else "other",
                        precision="site" if exact else "area")
        pool = dict(a=site("paid",True,True),b=site("free_verified",False,True),
                    c=site("free_reported",True,False),d=site("free_verified",True,True),
                    e=site("variable",True,True))
        scores = {k:[(score,)]*5 for k,score in zip(pool,[80.4,80.4,79.8,79.6,80.5])}
        cells = dict(a=4,b=3,c=1,d=1,e=2)
        self.assertEqual(cards(pool,scores,cells,"all"),["e","d","b"])
        self.assertEqual(cards(pool,scores,cells,"free"),["d","b"])
        self.assertEqual(cards(pool,scores,cells,"beach"),["d"])
        self.assertEqual(cards({},scores,cells,"all"),[])

    def test_exclusions_precede_comparison(self):
        cells = dict(a=0,b=0,c=0,d=1,e=2)
        self.assertEqual([classify("a",k,{"c","d","e"},cells,["e"]) for k in [None,*cells]],
                         ["empty","home","fee","shared","short","qualifies"])

    def test_repeated_drive_still_one_route_and_one_late_setup_loss(self):
        move = dict(origin="a",local=["b"],target="b",group="qualifies",kind="move",
                    far=True,all_far=False,noon=True,gain=9,afterSetup=7)
        later = {**move,"noon":False,"gain":5,"afterSetup":4}
        watch = dict(origin="b",target="b",local=[],group="empty",kind="watch",
                     far=True,all_far=True,noon=False)
        fewer = {**move,"kind":"stay","target":"a","group":"short","noon":False,
                 "gain":0,"afterSetup":-2}
        row = tally([move,later,watch,fewer])
        self.assertEqual([row[k] for k in ("drives","named","qualifies_noon","fewer","fewer_noon","all_far")],
                         [1,2,1,0,1,1])

    def test_inconsistent_results_are_rejected(self):
        row = dict(index=0,scope="free",origin="a",local=["s"],gain=-1)
        with patch("pick_distance.decisions",return_value=[(row,{})]):
            self.assertEqual(reconcile({},[deepcopy(row)]),[row])
            for changed in [[],[row,row],[dict(row,gain=0)],[dict(row,index=1)]]:
                with self.assertRaises(ValueError):
                    reconcile({},changed)

    def test_midnight_disagreement_is_rejected(self):
        pool = [dict(id=str(i),lat=25,lon=-112,state="BC" if i else "BCS",
                     kind="campground",review="check_local") for i in range(32)]
        run = dict(init="2026-12-28T00:00:00Z",fetched="2026-12-28T07:30:00Z")
        with self.assertRaisesRegex(ValueError,"Incompatible local dates"):
            list(decisions(dict(sites=pool,runs=[None,run])))
