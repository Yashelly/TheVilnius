import json
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path

from shapely.geometry import LineString, Point

from harness.context import ROOT
from harness.lighting_cache import crop, spatial_catalog
from harness.lighting_sources import layer_files, read_layer
from harness.street_lighting import (
    Street,
    compile_city,
    designation_height,
    unique_pairs,
)
from harness.street_space import StreetIndex


class StreetLighting(unittest.TestCase):
    def test_designations_and_ambiguous_neighbours(self):
        for label, height in [
            ("H-6M", 6),
            ("H-6,5 m G", 6.5),
            ("H-8.5 G", 8.5),
            ("S-96/30 G", None),
            ("H85/60/166 G", None),
        ]:
            self.assertEqual(designation_height(label), height)
        self.assertEqual(
            unique_pairs([Point(0, 0), Point(5, 0), Point(5.4, 0)], [Point(0.5, 0), Point(5, 0)], 1), {0: 0}
        )

    def test_offline_raw_cache_does_not_need_writable_derived_files(self):
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory)
            context = SimpleNamespace(cache=src, offline=True, records={})
            point = {"id": "p", "geometry": {"coordinates": [25.2, 54.7]}}
            db = spatial_catalog(
                context, {"id": "fixture"}, [25, 54, 26, 55], lambda: ([point], [(25.1, 54.8, "unknown")])
            )
            self.assertEqual(list(src.iterdir()), [])
            self.assertEqual(crop(db, (25, 54, 26, 55)), ([point], [(25.1, 54.8, "unknown")]))
            self.assertEqual(crop(db, (25.3, 54.8, 26, 55)), ([], []))

    def test_partial_pages_fail_build(self):
        class Cache:
            def fetch(self, key, url):
                path = Path(directory) / "response"
                path.write_text(
                    json.dumps({"count": 2} if key.endswith("count.json") else {"features": []})
                )
                return path

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                spec = {"service": "https://example.org", "oid": "id", "fields": "id"}
                count, pages = layer_files(Cache(), "test", "poles", spec)
                read_layer("poles", spec, count, pages)

    def test_observed_layout_and_analogue(self):
        spec = json.loads((ROOT / "configs/vilnius-lighting.json").read_text())
        frame = StreetIndex((25, 54, 25.1, 54.1))

        def geo(x, y):
            return {"x": frame.lon + x / frame.xscale, "y": frame.lat + y / 111200}

        positions = [{"geometry": geo(x, 5), "attributes": {"GlobalID": str(x)}} for x in (10, 30, 50, 70)]
        construction = [
            {
                "geometry": geo(10, 5),
                "attributes": {"atramos_id": "one", "atramos_pa": "H-6M", "konstrukci": "6"},
            }
        ]
        streets = [
            Street(i, {"highway": "residential", "lit": lit}, LineString([(0, y), (90, y)]), 6)
            for i, y, lit in [(1, 0, "yes"), (2, 80, "yes"), (3, 160, "no"), (4, 240, None)]
        ]
        raw = {"positions": positions, "construction": construction, "temperature": []}
        features, gaps = compile_city(spec, raw, frame, streets, [], [])
        self.assertEqual(len([f for f in features if f["properties"]["positionEvidence"] == "Observed"]), 4)
        self.assertEqual(features[0]["properties"]["height"], 6)
        self.assertEqual(features[0]["properties"]["heightEvidence"], "Derived")
        inferred = [f for f in features if f["properties"]["positionEvidence"] == "Estimated"]
        self.assertTrue(inferred)
        self.assertEqual(
            {(f["properties"]["way"], f["properties"]["analogueWay"]) for f in inferred}, {(2, 1)}
        )
        self.assertEqual([g[2] for g in gaps], ["unknown"])
        self.assertEqual((features, gaps), compile_city(spec, raw, frame, streets, [], []))

    def test_unreviewed_bridge_needs_mount_evidence_and_cannot_supply_street_spacing(self):
        from shapely.geometry import box
        spec = json.loads((ROOT / "configs/vilnius-lighting.json").read_text())
        frame = StreetIndex((25, 54, 25.1, 54.1))
        def location(x):
            return (frame.lon + x / frame.xscale, frame.lat + 3 / 111200)

        positions = [{"geometry": dict(zip(("x", "y"), location(x))), "attributes": {"GlobalID": str(x)}}
                     for x in (10, 30, 50, 70)]
        construction = [{"geometry": positions[i]["geometry"], "attributes": {"atramos_id": str(i+1), "atramos_pa": label}}
                        for i, label in enumerate(["opaque", "H-8M"])]
        raw = dict(positions=positions, construction=construction, temperature=[])
        streets = [Street(i, {"highway": "residential", "lit": "yes"},
                          LineString([(0, y), (90, y)]), 6) for i, y in ((1, 0), (2, 80))]
        lamps = [(23, location(50), {"highway": "street_lamp", "lamp_mount": "wall"})]
        crossings = [(31, location(70), {"lit": "yes"})]
        features, _ = compile_city(spec, raw, frame, streets, lamps, crossings, [(777, box(-1,-5,91,5))])
        self.assertEqual([f["properties"]["style"] for f in features],
                         ["unresolved-mount", "pendant", "wall", "unresolved-mount"])
        self.assertEqual(features[-1]["properties"]["heads"], [])
        self.assertTrue(all(f["properties"]["bridgeOutline"] == 777 for f in features))

    def test_building_mounts_respect_courtyards_walls_and_observed_positions(self):
        from shapely.geometry import Polygon, mapping
        from harness.lighting_footprints import resolve_building_mounts
        outline = [(25,54), (25.01,54), (25.01,54.01), (25,54.01)]
        court = [(25.004,54.004), (25.006,54.004), (25.006,54.006), (25.004,54.006)]
        buildings = [{"id": "block", "geometry": mapping(Polygon(outline, [court]))}]
        cases = [
            ("pendant", [25.001,54.003], True),       # Shaft in the building
            ("twin-lantern", [24.99999,54.003], True), # Unverified paired brackets at facade
            ("bowl", [25.005,54.005], False),         # Open courtyard
            ("pendant", [24.999,54.003], False),      # Roadside
            ("wall", [25.000001,54.003], False),      # Explicit wall fitting
            ("wall", [25.001,54.003], True),          # Far from any wall
        ]
        for style, coords, conflict in cases:
            with self.subTest(style=style, coordinates=coords):
                lamp = {"id": "observed", "geometry": {"type": "Point", "coordinates": list(coords)},
                        "properties": {"style": style, "height": 7, "heads": [{}]}}
                resolve_building_mounts([lamp], buildings)
                self.assertEqual(lamp["properties"].get("buildingConflict"), "block" if conflict else None)
                self.assertEqual(lamp["properties"]["heads"], [] if conflict else [{}])
                self.assertEqual(lamp["geometry"]["coordinates"], coords)

    @unittest.skipUnless((ROOT / "generated/pilot/scene.json").exists(), "Build the pilot first.")
    def test_gediminas_roof_and_three_bridge_installations(self):
        from collections import Counter
        scene = json.loads((ROOT / "generated/pilot/scene.json").read_text())
        rows = [f["properties"] for f in scene["street_lighting"]["features"]]
        roof = [p for p in rows if p.get("buildingConflict") == "building-grpk-0b87b2b8-6a62-405c-9c41-b6be13b1c6a1"]
        self.assertTrue(roof)
        self.assertTrue(all(p["style"] == "unresolved-mount" and not p["heads"] for p in roof))
        self.assertTrue(any(p["style"] == "twin-lantern" and p["heads"] for p in rows))
        for deck, styles in [
            (391282314, {"railing", "unresolved-mount"}),
            (391284473, {"globe-cluster", "unresolved-mount"}),
            (407497120, {"pendant", "unresolved-mount"}),
        ]:
            on_deck = Counter(p["style"] for p in rows if p.get("bridgeOutline") == deck)
            self.assertEqual(set(on_deck), styles)
