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
    def test_partial_row_uses_the_mapped_side_and_never_moves_the_mapped_door(self):
        # Matching rows on both walls. The wider spacing does not tell us
        # whether the doors are in the recesses or on the projecting bays.
        poly = box(-33, -7, 33, 7)
        for x in (-22, 0, 22):
            poly = poly.difference(box(x-4, 5.8, x+4, 8)).union(box(x-2, -8.2, x+2, -7))
        f = block(poly)
        f["properties"]["floors"] = 5
        self.assertNotIn("panel_entrances", place(f))
        for y in (5.8, -8.2):
            result = place(f, node(.4, y))
            self.assertEqual(result["panel_entrances"], [[x, round(y+.6, 1)] for x in (-22, .4, 22)])
            self.assertEqual(result["entrance_basis"].count("Mapped staircase"), 1)
            self.assertEqual(sum(v.startswith("Estimated") for v in result["entrance_basis"]), 2)
        opposite = place(f, node(0, 5.8), node(-22, -8.2, 2))
        self.assertEqual(len(opposite["panel_entrances"]), 2)

    def test_residential_end_stair_can_continue_a_row_but_a_weak_or_misaligned_marker_cannot(self):
        poly = unary_union([box(-32, -7, 32, 7), box(-24, -8.2, -20, -7), box(-2, -8.2, 2, -7)])
        f = block(poly)
        f["properties"]["floors"] = 5
        self.assertEqual(len(place(f, node(22, -7))["panel_entrances"]), 3)
        for marker in (node(22, -7, kind="yes"), node(16, -7), node(22, 7)):
            self.assertEqual(len(place(f, marker)["panel_entrances"]), 1)
        self.assertNotIn("panel_entrances", place(f))

    def test_short_pitch_needs_a_full_row_and_no_courtyard(self):
        def slab(length):
            poly = box(-length, -8, length, 8)
            for x in (-24, -8, 8, 24):
                poly = poly.difference(box(x-4, -9, x+4, -6.8))
            return poly

        for poly in (slab(32), rotate(slab(32), 38), Polygon(list(slab(32).exterior.coords)[::-1])):
            f = block(poly)
            f["properties"]["floors"] = 5
            self.assertEqual(len(place(f)["panel_entrances"]), 4)
        for poly in (slab(48), slab(32).difference(box(-2, -2, 2, 2))):
            f = block(poly)
            f["properties"]["floors"] = 5
            self.assertNotIn("panel_entrances", place(f))

    def test_stepped_nine_storey_row_requires_both_widths_and_aligned_recesses(self):
        poly = Polygon([(-25,-9), (-17,-9), (-17,-5.5), (-8,-5.5), (-8,-6.7),
                        (6.5,-6.7), (6.5,-5.5), (18.5,-5.5), (18.5,-6.7), (25,-6.7), (25,9), (-25,9)])
        self.assertEqual(place(block(poly))["panel_entrances"], [[-12.5,-5.5], [12.5,-5.5]])
        self.assertEqual(place(block(poly), node(0, 9))["panel_entrances"], [[0, 9]])
        self.assertNotIn("panel_entrances", place(block(poly.union(box(-25,-7,-8,-5.5)))))

    def test_do_not_replace_automatic_projecting_cores_unless_a_map_is_partial(self):
        poly = unary_union([box(-23, -6, 23, 6), box(-14.5, 6, -8.8, 7.4), box(8.8, 6, 14.5, 7.4)])
        f = block(poly)
        f["properties"]["fabric"]["family"] = "panel-loggia"
        self.assertNotIn("panel_entrances", place(f))
        self.assertEqual(len(place(f, node(11.5, 7.4))["panel_entrances"]), 2)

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
