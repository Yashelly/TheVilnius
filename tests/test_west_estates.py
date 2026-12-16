"""Regression checks for the west district models and the mapped courts."""
import math
import unittest

from shapely.geometry import Polygon
from shapely.ops import unary_union

from harness.architecture import Model, architecture_catalogs
from harness.context import ROOT, area
from harness.landmark_queue import tv_tower
from harness.landmark_west_estates import _roof_and_walls, _local_wing, press_palace
from harness.landmark_next import _Surfaces


class WestEstates(unittest.TestCase):
    def test_press_palace_is_available_in_both_source_windows(self):
        for owner in ("virsuliskes-blocks", "laisves-northern-deck"):
            records = [row for _, rows in architecture_catalogs(area(owner), (ROOT/"configs").joinpath)
                       for row in rows if row["target"] == "building-osm-relation-7127692"]
            self.assertEqual([row["recipe"] for row in records], ["press_palace"])

    def test_footprint_and_open_courts_survive_triangulation(self):
        site = Polygon([(0, 0), (80, 0), (80, 80), (0, 80)],
                       [[(8, 8), (31, 8), (31, 16), (8, 16)], [(41, 52), (46, 52), (46, 61), (41, 61)]])
        model, surfaces = Model(), _Surfaces()
        _roof_and_walls(surfaces, site, -1, 10, "#883311", "#332244")
        surfaces.finish(model)
        roof, = [part for part in model.parts if part["color"] == "#332244"]
        points = [(x, z) for x, y, z in roof["vertices"]]
        triangles = [Polygon([points[i] for i in face]) for face in roof["faces"]]
        self.assertTrue(site.equals(unary_union(triangles)))
        wing = _local_wing(site, 16, (10, 0, 63, 54))
        self.assertTrue(site.covers(wing))
        self.assertLess(wing.area, site.area)

    def test_shallow_bends_preserve_both_ribbed_fronts(self):
        from shapely.affinity import rotate
        site = rotate(Polygon([(-42, -39), (32, -39), (32, 8.7), (33.6, 8.7),
                               (33.61, 13.7), (33.65, 42.2), (33.65, 47.5), (-42, 47.5)],
                              [[(-20, 13), (-4, 13), (-4, 26), (-20, 26)],
                               [(-24, -20), (13, -20), (13, 8), (-24, 8)]]), 21.47, origin=(0, 0))
        model = Model()
        press_palace(model, dict(ring=site.exterior.coords, height=64,
                                 courtyards=[r.coords for r in site.interiors]))
        ribs = [p for p in model.parts if p["kind"]=="box" and p["size"][1]>50]
        self.assertEqual(len(ribs), 30)

    def test_tower_preserves_tip_and_open_glazed_ring(self):
        def ring(r):
            return [(r*math.cos(a*math.pi/12), r*math.sin(a*math.pi/12)) for a in range(24)]
        radii = dict(shaft=8, restaurant=18, cap=13, base_mast=1.7, upper_mast=1.2, antenna=.7)
        model = Model()
        tv_tower(model, dict(ring=ring(24), part_rings={k:ring(v) for k,v in radii.items()}))
        cylinders = [p for p in model.parts if p["kind"] == "cylinder"]
        self.assertAlmostEqual(max(p["center"][1]+p["height"]/2 for p in cylinders), 326.4)
        lower, = [p for p in cylinders if abs(p["center"][1]-164) < p["height"]/2]
        upper, = [p for p in cylinders if abs(p["center"][1]-171) < p["height"]/2]
        self.assertGreater(lower["top"], upper["top"] + 3)
        self.assertTrue(any(p["kind"]=="beam" and p["start"][1]==167.72 for p in model.parts))
