"""Synthetic networks for the RNC study. No roads or forecasts needed."""
import struct
import unittest

import rnc_network as n


def line(net,key,a,b,points,cost=1000,both=True,unpaved=False):
    ys,xs = zip(*points)
    net.add(key,a,b,cost,points,(min(xs),max(xs),min(ys),max(ys)),both,unpaved)


class RoadTest(unittest.TestCase):
    def test_distance_to_geometry_between_vertices(self):
        from rnc_verify import segment_gap
        self.assertAlmostEqual(segment_gap([(30,-116.1),(30,-115.9)],(30,-116)),0)
        self.assertGreater(segment_gap([(30.01,-116),(30.01,-116)],(30,-116)),1)
        self.assertLess(segment_gap([(30.01,-116),(30.01,-116)],(30,-116)),1.25)

    def test_geometry(self):
        blob = n.HEADER.pack(b"GP\x00\x03",6365,-116,-115,30,31,1,2,2)
        blob += struct.pack("<4d",-116,30,-115,31)
        coords,box = n.geometry(blob)
        self.assertEqual(coords,[(30,-116),(31,-115)])
        self.assertEqual(box,(-116,-115,30,31))
        for bad in (blob[:-1],blob+b"?",blob[:4]+struct.pack("<i",4326)+blob[8:],
                    blob[:-8]+struct.pack("<d",32)):
            with self.assertRaises(ValueError):
                n.geometry(bad)

    def test_vehicle_and_surface(self):
        values = ["Carretera","Con pavimento","Habilitado","En operación","Federal","Un sentido"]
        self.assertEqual(n.enabled(*values),(False,False))
        for i,v in enumerate(["Vereda","Sin pavimento","Deshabilitado","Planeado",
                              "Particular","Cerrada en ambos sentidos"]):
            changed = values.copy()
            changed[i] = v
            self.assertEqual(n.enabled(*changed),(False,True) if i==1 else None)
        values[0],values[1],values[-1] = "Avenida","N/A","Dos sentidos"
        self.assertEqual(n.enabled(*values),(True,False))
        values[0] = "Camino"
        self.assertEqual(n.enabled(*values),(True,True))

    def test_shortest_uses_cumulative_length_with_direction(self):
        pts = [(30+d,-116) for d in (0,.1,.3,.4)]
        net = n.Network({"a":pts[1],"b":pts[2]})
        line(net,1,1,2,pts,cost=40000,both=False)
        self.assertEqual(net.solve("b","a",3,"motor"),("disconnected",None))
        self.assertAlmostEqual(net.solve("a","b",1,"motor")[1],20000,places=5)
        self.assertEqual(len(n.measure(net,{("a","b"),("b","a")})),18)

    def test_unshared_crossing_and_distinct_vertices(self):
        mid = (30,-116)
        net = n.Network({"a":(30.1,-116),"b":(30,-115.9),"x":mid})
        line(net,1,1,2,[net.pins["a"],mid,(29.9,-116)])
        line(net,2,3,4,[(30,-116.1),mid,net.pins["b"]])
        self.assertEqual(net.solve("a","b",3,"motor"),("disconnected",None))
        self.assertEqual(net.solve("a","x",3,"motor")[0],"found")

    def test_local_exception_applies_to_entire_line(self):
        a,b = (30,-116),(30.6,-116)
        inner = (30.1,-116)
        net = n.Network({"a":a,"b":b})
        line(net,1,1,2,[a,inner],unpaved=True)
        line(net,2,2,3,[inner,b],cost=30000,unpaved=True)
        line(net,3,2,3,[inner,b],cost=50000)
        self.assertEqual(net.solve("a","b",1,"motor"),("found",31000))
        self.assertEqual(net.solve("a","b",1,"local"),("found",51000))
        self.assertEqual(net.solve("a","b",1,"paved"),("endpoint",None))
        # A rural link that loops outside the approach zone loses its exception.
        curved = n.Network(net.pins)
        line(curved,1,1,2,[a,(30.2,-116),inner],unpaved=True)
        line(curved,2,2,3,[inner,b])
        self.assertEqual(curved.solve("a","b",1,"local"),("endpoint",None))

    def test_missing_endpoint_is_distinct_from_zero_distance(self):
        net = n.Network({"a":(30,-116),"b":(30.02,-116)})
        line(net,1,1,2,[(30,-116),(30,-116.1)])
        self.assertEqual(net.solve("a","b",1,"motor"),("endpoint",None))
        self.assertEqual(net.solve("a","b",3,"motor"),("found",0.))


class RoadReplayTest(unittest.TestCase):
    def test_alternative_graph_construction_on_generated_database(self):
        import sqlite3
        from rnc_verify import check
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.execute("""CREATE TABLE red_vial(fid INTEGER PRIMARY KEY,UNION_INI,UNION_FIN,LONGITUD,
                      geom,TIPO_VIAL,COND_PAV,ESTATUS,CONDICION,ADMINISTRA,CIRCULA)""")
        conn.execute("CREATE TABLE rtree_red_vial_geom(id,minx,maxx,miny,maxy)")

        def insert(fid,a,b,ys,unpaved=False,single=False,owner="Federal"):
            length = (max(ys)-min(ys))*111195
            box = (-116,-116,min(ys),max(ys))
            data = n.HEADER.pack(b"GP\x00\x03",6365,*box,1,2,len(ys))
            data += b"".join(n.POINT.pack(-116,lat) for lat in ys)
            conn.execute("INSERT INTO red_vial VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                         (fid,a,b,length,data,"Camino","Sin pavimento" if unpaved else "Con pavimento",
                          "Habilitado","En operación",owner,"Un sentido" if single else "Dos sentidos"))
            conn.execute("INSERT INTO rtree_red_vial_geom VALUES (?,?,?,?,?)",(fid,*box))

        insert(1,1,2,[29.9,30.,30.1],single=True)
        insert(2,2,3,[30.1,30.3,30.4],unpaved=True)
        insert(3,3,4,[30.4,30.5])
        insert(4,1,4,[29.9,30.5],owner="Particular")
        pairs = {("a","b"),("b","a")}
        pins = {"a":(30,-116),"b":(30.5,-116)}
        graph = n.build(conn,pins)
        self.assertEqual(graph.audit["motor"],3)
        rows = n.measure(graph,pairs)
        check(conn,pins,pairs,rows)
        self.assertEqual(sum(row["metres"] is not None for row in rows),3)

    def test_strict_excess_and_pair_deduplication(self):
        import rnc_study as study
        self.assertEqual(study.classify(100.9999,100),"within")
        self.assertEqual(study.classify(101.,100),"over")
        self.assertEqual(study.classify(None,100),"missing")
        calls = [dict(start="a",end="b",side="wider",limit=100,first=1,last=i,
                      loose=87,screened=None) for i in (4,5,6)]
        records = [dict(start="a",end="b",radius=r,mode=mode,state=state,metres=m)
                   for r in n.RADII for mode,state,m in
                   [("motor","found",99000),("local","found",102000),("paved","endpoint",None)]]
        counts = list(study.summarize(list(study.compare(calls,records))))
        self.assertEqual(len(counts),18)
        full = next(row for row in counts if row["sample"]=="all_windows" and row["offer"]=="both")
        self.assertEqual((full["new_over"],full["new_over_pairs"],full["lost"]),(3,1,0))
        self.assertEqual(full["paved_endpoint"],3)
        self.assertEqual(full["screened_missing"],3)
        for row in counts:
            for mode in n.MODES:
                self.assertEqual(sum(row[mode+"_"+k] for k in
                    ("over","within","endpoint","disconnected")),row["calls"])
