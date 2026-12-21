# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise entrance placement on synthetic WGS84 outlines."""

from copy import deepcopy
from math import cos, radians
import unittest

from shapely.affinity import rotate
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from scripts.panel_entrances import apply_entrances

LAT = 54.7


def coords(x, y, lat=LAT):
    return [25 + x / (111320 * cos(radians(lat))), LAT + y / 111132]


def node(x, y, ref=1, kind="staircase", path=None):
    lon, lat = coords(x, y)
    row = dict(node=ref, lon=lon, lat=lat, kind=kind, flats=False, connected=bool(path))
    if path:
        row["approach_from"] = coords(*path)
    return row


def block(poly):
    rings = [poly.exterior, *poly.interiors]
    return dict(id="building-osm-way-123", geometry=dict(type="Polygon",
                coordinates=[[coords(*point) for point in ring.coords] for ring in rings]),
                properties=dict(floors=9, fabric=dict(family="panel-relief", roof="flat")))


def place(feature, *nodes, lat=LAT):
    return apply_entrances(feature, nodes, origin_lat=lat)["properties"]["fabric"]


def repeated():
    return unary_union([box(-22, -6, 22, 7), *[box(x-2, -7, x+2, 12) for x in (-11, 11)]])


class EntranceLayout(unittest.TestCase):
    def test_split_sides_same_across_ring_order_and_node_order(self):
        points = [(40, 0), (40, 12), (0, 12), (0, 0), (5, 0), (20, 0), (21, 0)]
        a = node(5, 0, 10)
        b = node(21, 0, 2, kind="yes")
        f = block(Polygon(points))
        original = deepcopy(f)
        result = place(f, a, b)
        self.assertEqual(f, original)
        self.assertEqual(result, place(block(Polygon(points[::-1])), b, a))
        self.assertEqual(result["panel_entrances"], [[-15, -6], [1, -6]])
        self.assertEqual(result["entrance_basis"], ["Mapped staircase", "Mapped entrance"])
        self.assertEqual(result["entrance_reference"]["url"], "https://www.openstreetmap.org/way/123")
        self.assertEqual(place(f, a, lat=0)["panel_entrances"][0][0], round(-15 / cos(radians(LAT)), 3))

    def test_no_manual_override_or_duplicate_centres(self):
        f = block(box(-10, -5, 10, 5))
        self.assertEqual(place(f, node(0, -5), node(1, -5, 2))["panel_entrances"], [[0, -5]])
        f["properties"]["fabric"]["panel_entrances"] = [[-4, 5]]
        self.assertIs(apply_entrances(f, [node(1, -5)], origin_lat=LAT), f)

    def test_reject_courtyards_stale_coordinates_ambiguous_corners_and_excess_rows(self):
        f = block(box(-40, -10, 40, 10).difference(box(-4, -4, 4, 4)))
        for nodes in ([node(0, -4)], [node(-40, -10)], [node(0, 10.3)],
                      [node(-40, -10, path=(-42, -12))], [node(i*3, 10, i) for i in range(-8, 9)]):
            self.assertNotIn("panel_entrances", place(f, *nodes))

    def test_corner_needs_matching_path_or_nearly_straight_wall(self):
        f = block(box(-20, -8, 20, 8))
        for path, expected in [((20, 12), [18.85, 8]), ((25, 8), [20, 6.85])]:
            result = place(f, node(20, 8, path=path))
            self.assertEqual(result["panel_entrances"], [expected])
            self.assertIn("Estimated", result["entrance_basis"][0])
        bent = block(Polygon([(-20, -8), (20, -8), (20, 7.7), (4, 8), (-20, 8)]))
        self.assertEqual(place(bent, node(4, 8))["panel_entrances"], [[2.85, 8]])

    def test_unlabelled_path_cannot_replace_mapped_entrances(self):
        f = block(box(-20, -8, 20, 8))
        a = node(-10, -8, 1, "approach", (-10, -10))
        b = node(10, -8, 2, "approach", (10, -10))
        self.assertNotIn("panel_entrances", place(f, a))
        self.assertEqual(place(f, a, b)["panel_entrances"], [[-10, -8], [10, -8]])
        self.assertEqual(place(f, a, b, node(0, 8, 3))["panel_entrances"], [[0, 8]])

    def test_paired_plan_needs_repetition_and_yields_to_conflicting_stairs(self):
        f = block(repeated())
        self.assertEqual(place(f)["panel_entrances"], [[-11, -9.5], [11, -9.5]])
        self.assertEqual(place(f, node(-10.8, -7))["panel_entrances"], [[-10.8, -9.5], [11, -9.5]])
        self.assertEqual(place(f, node(-11, 12))["panel_entrances"], [[-11, 9.5]])
        self.assertNotIn("panel_entrances", place(f, node(-9, 12)))
        self.assertNotIn("panel_entrances", place(block(repeated().intersection(box(0, -8, 22, 14)))))
        self.assertEqual(len(place(block(rotate(repeated(), 47)))["panel_entrances"]), 2)
        f["properties"]["floors"] = 5
        self.assertNotIn("panel_entrances", place(f))
