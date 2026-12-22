# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from scripts.entrance_source import read_entrances, read_walk_obstacles


BUILDING = "building-osm-way-100"
STAMP = "2025-08-12T03:04:05Z"


def extract(path, doors, ways=(), building="apartments", closed=True):
    """Write an OSM building with test nodes on its south wall, numbered from one."""
    root = ET.Element("osm", version="0.6")

    def tags(element, values):
        for key, value in values.items():
            ET.SubElement(element, "tag", k=key, v=value)

    def node(ref, x, y, values):
        entry = ET.SubElement(root, "node", id=str(ref), timestamp=STAMP,
                              lon=str(25 + x * .0001), lat=str(54 + y * .0001))
        tags(entry, values)

    for ref, values in enumerate(doors, 1):
        node(ref, ref, 0, values)
    right = len(doors) + 1
    for ref, point in enumerate([(0, 0), (right, 0), (right, 2), (0, 2),
                                 (1, -1), (2, -1), (1, 1), (0, -1)], 50):
        node(ref, *point, {})
    outline = [50, *range(1, right), 51, 52, 53]
    if closed:
        outline.append(50)
    for ref, (refs, values) in enumerate([(outline, {"building": building}), *ways], 100):
        way = ET.SubElement(root, "way", id=str(ref))
        for i in refs:
            ET.SubElement(way, "nd", ref=str(i))
        tags(way, values)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


class EntranceSource(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "entrances.osm"

    def read(self, *args, **kwargs):
        extract(self.path, *args, **kwargs)
        return read_entrances(self.path, iter([BUILDING, BUILDING]))[BUILDING]

    def test_walk_obstacles_keep_ground_level_benches_and_fences_only(self):
        extract(self.path, [{"amenity": "bench"}, {"power": "pole", "layer": "1"}],
                [([54, 55], {"barrier": "fence"})])
        obstacles = read_walk_obstacles(self.path)
        self.assertCountEqual([list(g.coords) for g in obstacles.geometries],
                              [[(25.0001, 54.)], [(25.0001, 53.9999), (25.0002, 53.9999)]])

    def test_allowed_node_metadata_and_private_residential_staircase(self):
        doors = [{"entrance": "staircase", "access": "private", "addr:flats": "1-12",
                  "ref": "1", "addr:contact": "sample", "level": "0"},
                 {"entrance": "main"}, {"entrance": "yes", "door": "hinged"}]
        rows = self.read(doors, [([54, 1], {"highway": "steps"})])
        self.assertEqual(rows[0], dict(node=1, lon=25.0001, lat=54., kind="staircase",
                                      flats=True, connected=True, timestamp=STAMP, approach_from=[25.0001, 53.9999]))
        self.assertEqual([(r["node"], r["kind"], r["flats"], r["connected"]) for r in rows[1:]],
                         [(2, "main", False, False), (3, "yes", False, False)])
        self.assertTrue(all("approach_from" not in row for row in rows[1:]))

    def test_corner_direction_uses_only_the_adjacent_exterior_point(self):
        for refs in ([50, 57, 54], [54, 57, 50]):
            rows = self.read([{}], [(refs, {"highway": "footway"})])
            self.assertEqual([(r["node"], r["approach_from"]) for r in rows], [(50, [25., 53.9999])])
        for paths in ([[1, 56]], [[1, 50]], [[54, 1], [1, 55]]):
            row, = self.read([{"entrance": "yes"}], [(path, {"highway": "footway"}) for path in paths])
            self.assertFalse(row["connected"])
            self.assertNotIn("approach_from", row)

    def test_non_residential_and_unsafe_doors_never_become_approaches(self):
        blocked = [{"entrance": k} for k in ("no", "emergency", "exit", "service", "garage")]
        blocked.extend({"entrance": "yes", key: value} for key, value in (
            ("shop", "bakery"), ("office", "yes"), ("amenity", "clinic"), ("access", "no"),
            ("foot", "no"), ("door", "service"), ("emergency", "yes"), ("layer", "-1"), ("level", "1")))
        self.assertEqual(self.read(blocked, [([1, 54], {"highway": "footway"})]), [])
        self.assertEqual(self.read([{"entrance": "yes"}], building="retail"), [])
        self.assertEqual(self.read([{"entrance": "yes"}], closed=False), [])

    def test_shared_outline_node_is_ambiguous_even_if_only_one_building_is_requested(self):
        rows = self.read([{"entrance": "main"}, {"entrance": "yes"}],
                         [([1, 54, 57, 1], {"building": "retail"})])
        self.assertEqual([r["node"] for r in rows], [2])

    def test_both_ends_of_a_building_passage_are_excluded(self):
        for tunnel in ("building_passage", "yes"):
            ways = [([54, 1], {"highway": "footway"}), ([2, 55], {"highway": "steps"}),
                    ([1, 2], {"highway": "footway", "tunnel": tunnel})]
            self.assertEqual(self.read([{}, {"entrance": "yes"}], ways), [])

    def test_only_single_exterior_public_walking_endpoints_are_estimates(self):
        for highway in ("footway", "steps"):
            rows = self.read([{}], [([1, 54], {"highway": highway})])
            self.assertEqual([(r["kind"], r["connected"]) for r in rows], [("approach", True)])
        for tags in (dict(highway="service"), dict(highway="path"), dict(access="private"),
                     dict(foot="no"), dict(level="1"), dict(bridge="yes"), dict(indoor="yes")):
            self.assertEqual(self.read([{}], [([1, 54], dict({"highway": "footway"}, **tags))]), [])
        for paths in ([[1, 56]], [[1, 50]], [[54, 1, 55]], [[54, 1], [1, 55]], [[1, 54, 55, 1]]):
            self.assertEqual(self.read([{}], [(path, {"highway": "footway"}) for path in paths]), [])

    def test_invalid_ids_need_no_file_and_missing_valid_ways_have_empty_results(self):
        for ids in ([], [None, 100, "building-osm-way-0", "building-osm-way-01", "building-osm-way-100x",
                         "building-osm-way-9223372036854775808", "building-osm-relation-100"]):
            self.assertEqual(read_entrances(self.path, ids), {})
        extract(self.path, [{"entrance": "main"}])
        self.assertEqual(read_entrances(self.path, ["building-osm-way-500"]), {"building-osm-way-500": []})
        verified = read_entrances(self.path, [BUILDING, "building-osm-way-500"], verified_only=True)
        self.assertEqual(list(verified), [BUILDING])
        self.assertEqual(verified[BUILDING][0]["kind"], "main")
