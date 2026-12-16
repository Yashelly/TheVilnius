"""Integration checks against the actual, optionally built Stotis dataset."""

import json
import unittest
from collections import defaultdict
from heapq import heappop, heappush
from itertools import pairwise

from shapely.geometry import Point, shape

from harness.buildings import TO_METRIC
from harness.context import ROOT


def walk_length(features, way_ids, start, end):
    """Trace only consecutive vertices of the reviewed ways in the scene."""
    graph = defaultdict(list)
    for way in way_ids:
        matches = [
            f
            for f in features
            if f["properties"].get("osmId") == way and f["properties"]["kind"] in {"road", "path"}
        ]
        for feature in matches:
            props = feature["properties"]
            if props.get("tunnel") or props.get("indoor"):
                continue
            points = [tuple(point) for point in feature["geometry"]["coordinates"]]
            for a, b in pairwise(points):
                dist = Point(TO_METRIC(*a)).distance(Point(TO_METRIC(*b)))
                graph[a].append((b, dist))
                graph[b].append((a, dist))
    queue = [(0, start)]
    visited = set()
    while queue:
        distance, node = heappop(queue)
        if node == end:
            return distance
        if node not in visited:
            visited.add(node)
            for other, cost in graph[node]:
                if other not in visited:
                    heappush(queue, (distance + cost, other))
    raise AssertionError(f"Missing walking connection between {start} and {end}")


SCENE = ROOT / "generated/stotis/scene.json"


@unittest.skipUnless(SCENE.is_file(), "Build stotis to check the station-area transfers.")
class StationDistrictTests(unittest.TestCase):
    def test_coach_apron_and_boarding_island(self):
        scene = json.loads(SCENE.read_text())
        features = {f["id"]: f for f in scene["geography"]["features"]}
        apron = shape(features["osm-way-222790323-road-0"]["geometry"])
        island = shape(features["osm-way-1001978824-platform-0"]["geometry"])
        stop = shape(features["osm-node-5042002954-platform-0"]["geometry"])
        self.assertEqual(apron.geom_type, "Polygon")
        self.assertTrue(island.covers(stop))
        catalog = json.loads((ROOT / "configs/vilnius-stotis-architecture.json").read_text())
        anchors = next(spec["anchors"] for spec in catalog if spec["recipe"] == "coach_platform")
        for key in ("coach_a", "coach_b"):
            self.assertTrue(apron.covers(Point(anchors[key])))
        self.assertNotIn("osm-way-1001978824-path-0", features)

    def test_platforms_and_entrance_to_market_walk(self):
        scene = json.loads(SCENE.read_text())
        buildings = {item["id"]: shape(item["geometry"]) for item in scene["buildings"]["features"]}
        landmarks = {item["target"] for item in scene["architecture"]}
        geography = scene["geography"]["features"]
        entrances = (
            (4871081, (25.2842457, 54.6703909)),
            (24571032, (25.2820572, 54.6708542)),
            (26282639, (25.2858058, 54.6735809)),
        )
        for way_id, entry in entrances:
            key = f"building-osm-way-{way_id}"
            self.assertIn(key, landmarks)
            self.assertLess(buildings[key].boundary.distance(Point(entry)), 1e-8)
        rail = [f for f in geography if f["properties"]["kind"] == "rail"]
        self.assertTrue(any(f["properties"]["gauge_mm"] == 1520 for f in rail))
        platforms = [f for f in geography if f["properties"]["kind"] == "platform"]
        self.assertTrue(any(f["geometry"]["type"] == "Polygon" for f in platforms))
        self.assertTrue(any(f["properties"].get("osmId") == 5042002954 for f in platforms))

        rail_to_bus = [
            1144795285,
            439924545,
            439924544,
            1144795288,
            1144795289,
            705272907,
            439924538,
            309855626,
            443195103,
            269923138,
            1001978815,
            309855625,
            1001978816,
        ]
        bus_to_market = [
            1001978816,
            309855625,
            1001978815,
            269923138,
            443195103,
            309855626,
            439924538,
            439924539,
            1433951207,
            1433951208,
            269923134,
            309190130,
            309190133,
            309191800,
            1145568690,
            8021147,
            1487824718,
        ]
        station, coach, market = (point for _, point in entrances)
        # The boarding point is drawn beside the through path. Check its
        # actual offset without assuming a topological connection to that node.
        local_stop = next(f for f in platforms if f["properties"].get("osmId") == 534620219)
        boarding_point = Point(TO_METRIC(*local_stop["geometry"]["coordinates"]))
        shared_node = (25.2832305, 54.6707627)
        self.assertLess(boarding_point.distance(Point(TO_METRIC(*shared_node))), 1.5)
        via_stop = walk_length(geography, rail_to_bus, station, shared_node)
        via_stop += walk_length(geography, rail_to_bus, shared_node, coach)
        self.assertAlmostEqual(via_stop, 206, delta=5)
        self.assertAlmostEqual(walk_length(geography, rail_to_bus, station, coach), 206, delta=5)
        self.assertAlmostEqual(walk_length(geography, bus_to_market, coach, market), 650, delta=8)


OLD_TOWN = ROOT / "generated/old-town/scene.json"


@unittest.skipUnless(OLD_TOWN.is_file(), "Build old-town to check the museum access.")
class MuseumAccessTests(unittest.TestCase):
    def test_street_to_roof(self):
        scene = json.loads(OLD_TOWN.read_text())
        features = {item["id"]: item for item in scene["geography"]["features"]}
        catalog = json.loads((ROOT / "configs/vilnius-old-town-architecture.json").read_text())
        museum = next(spec for spec in catalog if spec["recipe"] == "mo_museum")
        paths = {name: features[feature] for name, feature in museum["mapped_paths"].items()}
        for feature in paths.values():
            self.assertEqual(feature["properties"]["architecture_target"], museum["target"])
        points = {name: feature["geometry"]["coordinates"] for name, feature in paths.items()}
        self.assertTrue(any(xy in points["street_passage"] for xy in points["hall_entry"]))
        route = ["hall_entry", "lower_flight", "half_landing", "upper_approach", "upper_flight", "roof_terrace"]
        for current, following in pairwise(route):
            self.assertEqual(points[current][-1], points[following][0])
        self.assertGreater(points["upper_flight"][0][1], points["upper_flight"][-1][1])
