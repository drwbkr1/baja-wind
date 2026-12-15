"""Synthetic, offline paired-grid checks."""
from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import grid_choice as grid
import test_outlook


class GridTests(unittest.TestCase):
    def test_design_and_privacy(self):
        grid.design()
        self.assertEqual(len(grid.ISSUES), 7)
        self.assertEqual((grid.ISSUES[4]-grid.ISSUES[3]).days,14)
        xy = {"station":(24.01912,-112.04567)}
        camp = dict(id="example", lat=25.456789, lon=-112.888888, forecast_point="rounded")
        points = grid.targets(xy,[camp],grid.FIRST)
        self.assertEqual(points,dict(xy, example=(25.46,-112.89)))
        self.assertEqual(grid.targets(xy,[camp],grid.EXAMPLE),{"example":points["example"]})
        a,b = [parse_qs(urlsplit(grid.query(points, grid.FIRST, m)).query) for m in grid.MODES]
        self.assertEqual((a.pop("cell_selection"),b.pop("cell_selection")), (["land"],["nearest"]))
        self.assertEqual(a,b)
        self.assertEqual(a["latitude"],["24.01912,25.46"])
        for other in [dict(camp,forecast_point=""),dict(camp,id="station")]:
            with self.assertRaises(ValueError):
                grid.targets(xy,[other],grid.FIRST)
        with self.assertRaises(ValueError):
            grid.targets(xy,[camp],datetime(2027,1,25))

    def test_retrieval_and_replay(self):
        sample = test_outlook.ForecastResponse()
        sample.init = grid.FIRST
        points = dict(zip("ab", sample.points))
        raw = json.dumps(sample.sample())
        receipt = dict(source=grid.stability.SOURCE,url=grid.query(points,grid.FIRST,"land"),
                       retrieved_utc="2026-12-15T00:00:00Z", init=grid.FIRST.isoformat()+"Z",
                       body=raw,sha256=grid.outlook.digest(raw.encode()))
        with patch.object(grid.collect,"now",return_value=datetime(2026,12,16)):
            data = grid.decode(receipt,points,grid.FIRST,"land")
            self.assertEqual(set(data),set(points))
            for change in [dict(body=raw+" "),dict(retrieved_utc="2026-12-17T00:00:00Z"),
                           dict(url=grid.query(points,grid.FIRST,"nearest")),dict(init="bad")]:
                with self.assertRaises(ValueError):
                    grid.decode(dict(receipt,**change),points,grid.FIRST,"land")
        grid.check_shared(dict(land=data,nearest=data))
        with self.assertRaises(ValueError):
            grid.check_shared(dict(land=data,nearest={"a":data["a"]}))
        with self.assertRaises(ValueError):
            grid.check_shared(dict(land=data,nearest=dict(data,a=dict(data["a"],speed=[5]*216))))
        with TemporaryDirectory() as tmp:
            target = Path(tmp)/"saved"
            grid.save_once(target,b"original")
            grid.save_once(target,b"original")
            with self.assertRaises(ValueError):
                grid.save_once(target,b"change")
            self.assertEqual(target.read_bytes(),b"original")

    def test_observation_equivalence_and_scoring(self):
        row = dict(init="week",start="day",a="CABOPULMO",b="other",km=80,common=[8,8,8],
                   observed_gap=2,predicted_gap=dict(raw=-1,offset=0,station_hour=1))
        changed = dict(row,predicted_gap=dict(raw=1,offset=2,station_hour=1))
        missing = dict(row,observed_gap=None,common=[5,8,8])
        pairs = grid.paired([row,missing],[changed,missing],"decisions")
        scores = {r["method"]:r for r in grid.station_table({"decisions":pairs}) if r["level"]=="all"}
        self.assertEqual([scores[m]["correct"] for m in grid.MODES],[0,1])
        self.assertEqual([scores[m]["mae_mph"] for m in grid.MODES],[3,1])
        self.assertEqual(scores["land_offset"]["ties"],1)
        self.assertEqual([scores["land"][k] for k in ("n","possible")],[1,2])
        for change in [dict(observed_gap=1),dict(common=[6,6,6]),dict(b="different"),
                       dict(predicted_gap=dict(raw=1,offset=2,station_hour=0))]:
            with self.assertRaises(ValueError):
                grid.paired([row],[dict(changed,**change)],"decisions")

    def test_count_target_switch_and_direction_of_action_changes(self):
        def decision(kind, target):
            return dict(kind=kind,target=target,daytime=60,cell="test",alternatives=["a","b"])
        def pair(a,b):
            return dict(land=decision(*a),nearest=decision(*b))
        rows = [pair(("move","a"),("move","b")), pair(("move","a"),("stay","home")),
                pair(("stay","home"),("move","b"))]
        plans = [dict(init=init.isoformat()+"Z",all=p,common=p)
                 for init in (*grid.ISSUES,grid.EXAMPLE) for p in rows]
        results = list(grid.camp_table(plans))
        self.assertEqual(len(results),16)
        for r in results:
            self.assertEqual((r["changed_action"],r["lost_move"],r["new_move"],r["switched_move"]),(2,1,1,1))
