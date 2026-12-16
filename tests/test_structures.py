import unittest

from shapely.geometry import LineString, Polygon, box

from harness.street_atlas import municipal_boundary
from harness.structures import group, structure_kind
from harness.traffic_network import bind_scene_decks


def member(way, kind, refs, coords, **tags):
    return dict(id=way, kind=kind, mode="road", tags=tags, refs=refs, line=LineString(coords))


class StructureInventory(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(structure_kind({"bridge": "yes"}), "bridge")
        self.assertEqual(structure_kind({"bridge": "viaduct"}), "bridge")
        self.assertEqual(structure_kind({"tunnel": "yes"}), "tunnel")
        self.assertEqual(structure_kind({"tunnel": "building_passage"}), "building-passage")
        self.assertEqual(structure_kind({"tunnel": "culvert", "waterway": "stream"}), "culvert")
        self.assertIsNone(structure_kind({"bridge": "no"}))

    def test_grouping_by_node_outline_and_name(self):
        members = [
            member(1, "bridge", [10, 11], [(0, 0), (0.001, 0)]),
            member(2, "bridge", [11, 12], [(0.001, 0), (0.002, 0)]),            # shares node 11 with 1
            member(3, "bridge", [20, 21], [(0, 0.0001), (0.002, 0.0001)]),       # parallel, inside the outline
            member(4, "bridge", [30, 31], [(0.05, 0), (0.051, 0)], **{"bridge:name": "X"}),
            member(5, "bridge", [40, 41], [(0.0505, 0.0005), (0.0515, 0.0005)], **{"bridge:name": "X"}),
            member(6, "tunnel", [12, 50], [(0.002, 0), (0.003, 0)]),            # shares a node but is a tunnel
        ]
        outline = (99, Polygon([(-0.0001, -0.0002), (0.0021, -0.0002), (0.0021, 0.0003), (-0.0001, 0.0003)]), {})
        groups, outline_of = group(members, [outline])
        sets = sorted(sorted(members[i]["id"] for i in g) for g in groups)
        self.assertEqual(sets, [[1, 2, 3], [4, 5], [6]])
        self.assertEqual(outline_of[0], [99])


class LaneDecks(unittest.TestCase):
    def test_lanes_take_the_drawn_deck_of_their_way(self):
        def feature(fid, kind, coords, **props):
            return dict(id=fid, type="Feature", geometry=dict(type="LineString", coordinates=coords),
                        properties=dict(kind=kind, **props))
        features = [
            feature("osm-way-7-bridge-0", "bridge", [[25.0, 54.0], [25.001, 54.0]], deck_outline_id="osm-way-8-bridge-0"),
            feature("osm-way-9-bridge-0", "bridge", [[25.01, 54.0], [25.011, 54.0]]),
            feature("osm-way-9-bridge-1", "bridge", [[25.02, 54.0], [25.021, 54.0]]),
            feature("osm-way-10-road-0", "road", [[25.03, 54.0], [25.031, 54.0]]),
        ]
        lanes = [dict(id="a", way=7, bridge=True, deck="osm-way-7-road-1", coordinates=[[25.0, 54.0], [25.001, 54.0]]),
                 dict(id="b", way=9, bridge=True, deck="osm-way-9-road-0", coordinates=[[25.0201, 54.0], [25.0209, 54.0]]),
                 dict(id="c", way=11, bridge=True, deck="osm-way-11-road-0", coordinates=[[25.04, 54.0], [25.041, 54.0]]),
                 dict(id="d", way=10, coordinates=[[25.03, 54.0], [25.031, 54.0]])]
        network = dict(lanes=lanes)
        counts = bind_scene_decks(network, features)
        self.assertEqual(lanes[0]["deck"], "osm-way-8-bridge-0")   # member of a modelled outline
        self.assertEqual(lanes[1]["deck"], "osm-way-9-bridge-1")   # nearest piece of a split way
        self.assertNotIn("deck", lanes[2])                         # not drawn: driven at terrain level
        self.assertNotIn("deck", lanes[3])
        self.assertEqual(counts, dict(changed=2, unbound=1))


class MunicipalBoundary(unittest.TestCase):
    def test_hairline_gap_between_districts_is_closed(self):
        west, east = box(0, 0, 0.01, 0.01), box(0.01 + 2e-8, 0, 0.02, 0.01)  # a 2 mm gap
        bare = west.union(east)
        crossing = LineString([(0.005, 0.005), (0.015, 0.005)])
        self.assertEqual(bare.intersection(crossing).geom_type, "MultiLineString")
        closed = municipal_boundary([west, east])
        self.assertEqual(closed.intersection(crossing).geom_type, "LineString")
        self.assertAlmostEqual(closed.area, box(0, 0, 0.02, 0.01).area, places=9)


if __name__ == "__main__":
    unittest.main()


class TunnelType(unittest.TestCase):
    def test_the_mapped_tunnel_value_reaches_the_tiles(self):
        from harness.geography_osm import _placement
        from harness.scene_tiles import RENDER_ALLOWLIST
        self.assertEqual(_placement({"tunnel": "building_passage", "layer": "-1"}),
                         {"tunnel": True, "tunnel_type": "building_passage", "layer": "-1"})
        self.assertEqual(_placement({"tunnel": "yes"})["tunnel_type"], "yes")
        self.assertNotIn("tunnel_type", _placement({"tunnel": "no"}))
        self.assertIn("tunnel_type", RENDER_ALLOWLIST["geography"])
