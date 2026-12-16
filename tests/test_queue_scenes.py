import json
import unittest

import numpy as np
from shapely.geometry import Point, Polygon, box, shape

from harness.context import ROOT
from harness.osm_footprints import roof_height


class QueueSceneTests(unittest.TestCase):
    def test_roof_returns_need_spatial_coverage(self):
        axis = np.arange(1, 21, 2)
        heights = np.full((10, 10), np.nan)
        polygon = box(0, 0, 20, 20)
        heights[:1] = 100
        self.assertIsNone(roof_height(polygon, axis, axis, heights))
        heights[:] = 15
        heights[0, 0] = 100
        self.assertEqual(roof_height(polygon, axis, axis, heights), 15)

    def test_built_area_links_resolve_in_game(self):
        inventory = json.loads((ROOT / "configs/vilnius-inventory.json").read_text())
        for slug, links in inventory["area_model_links"].items():
            with self.subTest(area=slug):
                path = ROOT / "generated" / slug / "scene.json"
                if not path.exists():
                    self.skipTest(f"Build {slug} to validate its real scene.")
                scene = json.loads(path.read_text())
                views = {v["id"] for v in scene["landmarks"] + scene.get("street_views", [])}
                roads = {v["id"]: v for v in scene.get("road_views", [])}
                features = {f["id"]: f for f in scene["buildings"]["features"] + scene["geography"]["features"]}
                models = {m["target"]: m for m in scene.get("architecture", [])}
                config = json.loads((ROOT / "configs" / f"{slug}.json").read_text())
                decks = {v["osm_bridge_outline"]: v["road_deck"] for v in
                         [*roads.values(), *config.get("context_bridges", [])] if v.get("road_deck")}
                footbridges = config.get("footbridge_decks", {})
                for view, spec in links.items():
                    self.assertIn(view, views | roads.keys())
                    if view in roads and roads[view].get("bridge_centerlines"):
                        for way in roads[view]["bridge_centerlines"]:
                            self.assertIn(f"osm-way-{way}-bridge-0", spec["targets"])
                    for target in spec["targets"]:
                        self.assertIn(target, features)
                        props = features[target]["properties"]
                        way = str(props.get("osmId"))
                        if view in roads and way in footbridges and target.endswith("-footbridge-deck-0"):
                            self.assertEqual(props["structure"], "deck-outline")
                            self.assertGreater(len(props["deck_axis"]), 1)
                            self.assertEqual(props["carriageway_width_m"], footbridges[way]["width_m"])
                            continue
                        if view in roads and way in roads[view].get("bridge_centerlines", []):
                            self.assertEqual(features[target]["properties"]["structure"], "centerline")
                            self.assertEqual(features[target]["properties"]["kind"], "bridge")
                            self.assertTrue(features[target]["properties"]["standalone_deck"])
                            continue
                        if view in roads and way in decks:
                            deck = features[target]["properties"]
                            self.assertEqual(deck["structure"], "deck-outline")
                            self.assertGreater(len(deck["deck_axis"]), 1)
                            self.assertEqual(deck["carriageway_width_m"], decks[way]["carriageway_width_m"])
                            continue
                        self.assertTrue(models[target]["parts"])
                        self.assertTrue(models[target]["sources"])

    @unittest.skipUnless((ROOT / "generated/taxi-park/scene.json").exists(), "Build the taxi park first.")
    def test_taxi_drive_reaches_the_roof(self):
        scene = json.loads((ROOT / "generated/taxi-park/scene.json").read_text())
        garage = next(f for f in scene["buildings"]["features"] if f["id"] == "building-osm-way-29497613")
        access = [f for f in scene["geography"]["features"] if "roof_access" in f["properties"]]
        self.assertTrue(all(f["properties"]["roof_access"]["target"] == garage["id"] for f in access))
        ramps = [f for f in access if not f["properties"]["roof_access"].get("level")]
        self.assertEqual(len(ramps), 1)
        ramp = ramps[0]
        self.assertTrue(shape(garage["geometry"]).covers(Point(ramp["geometry"]["coordinates"][-1])))
        self.assertEqual(ramp["properties"]["roof_access"]["height_m"], 6.4)
        aisles = [shape(f["geometry"]) for f in access if f["properties"]["roof_access"].get("level")]
        self.assertEqual(len(aisles), 2)
        landing = Point(ramp["geometry"]["coordinates"][-1])
        self.assertTrue(any(line.covers(landing) for line in aisles))
        self.assertTrue(aisles[0].intersects(aisles[1]))

    @unittest.skipUnless((ROOT / "generated/pilot/scene.json").exists(), "Build the pilot first.")
    def test_grand_ducal_courtyard_remains_open(self):
        scene = json.loads((ROOT / "generated/pilot/scene.json").read_text())
        model = next(m for m in scene["architecture"] if m["target"] ==
                     "building-grpk-20758473-25e7-443a-88cc-ff5026c4e18e")
        lon, lat = model["origin"]
        mid_lat = (scene["bbox"][1] + scene["bbox"][3]) / 2
        scale = 111320 * np.cos(np.radians(mid_lat))
        # Sample the sky above the inner court independently of the recipe partitions.
        court = Point((25.2889 - lon) * scale, (lat - 54.68612) * 111132)
        for part in model["parts"]:
            if part["kind"] != "mesh":
                continue
            for face in part["faces"]:
                vertices = [part["vertices"][i] for i in face]
                if min(y for x, y, z in vertices) > 2:
                    self.assertFalse(Polygon([(x, z) for x, y, z in vertices]).covers(court))
