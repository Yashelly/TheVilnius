# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic courtyard tests, in metres relative to a fictional block."""

from copy import deepcopy
from math import cos, radians
import unittest

from shapely import STRtree
from shapely.affinity import affine_transform
from shapely.geometry import LineString, Point, box, mapping

from scripts.entrance_walks import add_entrance_walks


LAT = 54.7
KEY = "building-osm-way-123"


def world(geometry):
    return affine_transform(geometry, (1 / (111320 * cos(radians(LAT))), 0, 0, 1 / 111132, 25.3, LAT))


def feature(name, geom, **props):
    return dict(id=name, type="Feature", geometry=mapping(world(geom)), properties=props)


def district(panel=False, reverse=False, path=False):
    outline = box(0, 0, 64, 12)
    entrances = [[-24, 6], [-8, 6], [8, 6], [24, 6]]
    family = "panel-loggia" if panel else "brick"
    fabric = dict(family=family, entrance_basis=["Mapped staircase"] * 4)
    fabric["panel_entrances" if panel else "apartment_entrances"] = entrances
    block = feature(KEY, outline.reverse() if reverse else outline, fabric=fabric, floors=5)
    street = feature("lane", LineString([(-5, 20), (67, 20)]), kind="path" if path else "road",
                     highway="footway" if path else "service", width=2 if path else 4)
    return dict(buildings=dict(features=[block]), geography=dict(features=[street]))


def walks(scene, **options):
    n = add_entrance_walks(scene, {KEY: []}, LAT, **options)
    rows = scene["buildings"]["features"][0]["properties"]["fabric"].get("entrance_walks", [])
    assert len(rows) == n
    return rows


class EntranceWalks(unittest.TestCase):
    def test_owner_only_no_routing_edges_and_no_duplicates(self):
        for panel in (True, False):
            for reverse in (True, False):
                for path in (True, False):
                    source = district(panel, reverse, path)
                    streets = deepcopy(source["geography"])
                    expected = [[i, 0, 7 if path else 6, 2, 0, "path" if path else "road"] for i in range(4)]
                    self.assertEqual(walks(source), expected)
                    self.assertEqual(streets, source["geography"])
                    before = deepcopy(source)
                    self.assertEqual(add_entrance_walks(source, {KEY: []}, LAT), 0)
                    self.assertEqual(source, before)

    def test_skew_tracks_the_near_edge_even_if_the_way_runs_backwards(self):
        source = district()
        street = source["geography"]["features"][0]
        street["geometry"] = mapping(world(LineString([(0, 18), (64, 24.4)])))
        other = deepcopy(source)
        other["geography"]["features"][0]["geometry"]["coordinates"] = street["geometry"]["coordinates"][::-1]
        rows = walks(source)
        self.assertEqual(rows, walks(other))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][4], -.1)
        self.assertAlmostEqual(rows[0][2], 4.79, places=2)

    def test_only_complete_joins_across_a_split_driveway(self):
        source = district()
        def lane(key, start, end):
            return feature(key, LineString([(start, 20), (end, 20)]), kind="road", highway="service", width=4)
        source["geography"]["features"] = [lane("a", 0, 24), lane("b", 24, 56)]
        # The second entrance straddles the split. Half of the last one would miss.
        self.assertEqual([row[0] for row in walks(source)], [0, 1, 2])

    def test_reject_inaccessible_or_unsuitable_destinations(self):
        for patch in (dict(access="private"), dict(highway="primary"), dict(foot="no"),
                      {"access:conditional": "no @ (night)"}, dict(service="parking_aisle"),
                      dict(bridge=True), dict(layer=1), dict(tunnel=True), dict(width=12),
                      dict(sidewalk={"left": "yes"}), dict(location="underground")):
            with self.subTest(patch=patch):
                source = district()
                source["geography"]["features"][0]["properties"].update(patch)
                self.assertEqual(walks(source), [])

    def test_do_not_duplicate_a_path_or_cross_a_private_one(self):
        source = district()
        source["geography"]["features"].extend([
            feature("walk", LineString([(8, 12), (8, 20)]), kind="path", highway="footway"),
            feature("private", LineString([(22, 16), (26, 16)]), kind="path", highway="footway", access="private")])
        self.assertEqual([row[0] for row in walks(source)], [2, 3])

    def test_clear_the_full_corridor_and_respect_precise_lawns(self):
        for layer, obstacle in [
                ("street_lighting", feature("lamp", Point(8, 16))),
                ("vegetation", feature("tree", Point(8.76, 15), trunk_diameter_m=.48)),
                ("buildings", feature("porch", box(7, 15, 9, 17))),
                ("land_cover", feature("parking", box(7, 15, 9, 17), cover="parking")),
                ("land_cover", feature("vilnius-mowing-7", box(7, 15, 9, 17), cover="lawn"))]:
            with self.subTest(layer=layer):
                source = district()
                source.setdefault(layer, dict(features=[]))["features"].append(obstacle)
                self.assertEqual([row[0] for row in walks(source)], [1, 2, 3])
        source = district()
        source["land_cover"] = dict(features=[feature("background", box(-5, -5, 70, 30), cover="lawn")])
        self.assertEqual(len(walks(source)), 4)

    def test_use_regional_barriers_even_when_omitted_from_the_render_scene(self):
        obstacles = STRtree([world(Point(8.4, 17)), world(LineString([(22, 16), (25, 16)]))])
        self.assertEqual([row[0] for row in walks(district(), walk_obstacles=obstacles)], [2, 3])

    def test_skip_missing_evidence_and_unconfirmed_singletons(self):
        self.assertEqual(add_entrance_walks(district(), {}, LAT), 0)
        source = district()
        source["architecture"] = [dict(target=KEY)]
        self.assertEqual(walks(source), [])
        for patch in (dict(entrance_basis=["Manual"] * 4),
                      dict(entrance_basis=["Mapped staircase"] + ["Estimated from repeated stair bays"] * 3),
                      dict(apartment_entrances=[[1, 2], None, [3, 4], [5, 6]])):
            source = district()
            source["buildings"]["features"][0]["properties"]["fabric"].update(patch)
            self.assertEqual(walks(source), [])
