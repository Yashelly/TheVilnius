import unittest

from harness.business_signs import letters_width, lettering, premise_kind, vertices_of


class LetteringTests(unittest.TestCase):
    def test_names_become_the_capitals_the_fascia_lettering_draws(self):
        self.assertEqual(lettering("Gintarinė vaistinė", 40), "GINTARINE VAISTINE")
        self.assertEqual(lettering("Šnekutis 24/7", 40), "ŠNEKUTIS")
        self.assertEqual(lettering("Caffeine", 4), "CAFF")
        self.assertGreater(letters_width("MW", 0.42), letters_width("II", 0.42))

    def test_vertex_counts_match_the_game_mesh(self):
        import json
        from pathlib import Path
        import shutil
        import subprocess
        root = Path(__file__).resolve().parents[1]
        if not shutil.which("node") or not (root / "game/node_modules/three").exists():
            self.skipTest("Needs Node and the viewer dependencies")
        parts = [{"kind": "box", "size": [1, 1, 1], "color": "#ffffff"}]
        parts += [dict(kind="fascia-letters", height=1, text=c, color="#ffffff")
                  for c in [*"ABCDEFGHIJKLMNOPQRSTUVWXYZŠ", "MAXIMA", "JŪSŲ NAMAMS"]]
        js = """
        import {signsGeometry} from './game/src/business-signs.js';
        const parts = JSON.parse(process.argv[1]);
        console.log(JSON.stringify(parts.map(part => {
          const g = signsGeometry({parts:[part]}, 2, () => [0,0,0]);
          return g.attributes.position.count;
        })));
        """
        counts = subprocess.check_output(["node", "--input-type=module", "-e", js, json.dumps(parts)], cwd=root)
        self.assertEqual(json.loads(counts), [vertices_of(part) for part in parts])

    def test_kinds_and_vertices(self):
        self.assertEqual(premise_kind({"shop": "supermarket"}), "shop:supermarket")
        self.assertEqual(premise_kind({"tourism": "hotel"}), "tourism:hotel")
        self.assertIsNone(premise_kind({"shop": "vacant"}))
        self.assertEqual(vertices_of({"kind": "box"}), 36)
        self.assertEqual(vertices_of({"kind": "fascia-letters", "text": "IBIS"}), (5 + 7 + 5 + 5) * 6)


class MergedLeafTest(unittest.TestCase):
    def test_one_model_per_leaf_keeps_ranges_and_offsets(self):
        from harness import scene_tiles as tiles
        frame = tiles.Frame((25.28, 54.69), 500)
        cell = frame.cell(25.2885, 54.6935)
        square = frame.square(*cell)
        centre = frame.unproject((square[0] + square[2]) / 2, (square[1] + square[3]) / 2)
        box = dict(kind="box", center=[1.0, 3.45, 0.0], size=[2, 0.7, 0.14], color="#123456", yaw=0)
        one = dict(type="Feature", id="signs-a", geometry=dict(type="Point", coordinates=list(centre)),
                   properties=dict(kind="business_signs", parts=[box]))
        east = frame.unproject((square[0] + square[2]) / 2 + 10, (square[1] + square[3]) / 2)
        two = dict(type="Feature", id="signs-b", geometry=dict(type="Point", coordinates=list(east)),
                   properties=dict(kind="business_signs", parts=[box, box]))
        members = [(tiles.split_feature("business_signs", f)[0], f) for f in (one, two)]
        model = tiles.merge_business_signs(frame, cell, members)
        self.assertEqual(model["kind"], "business_signs")
        self.assertEqual(len(model["parts"]), 3)
        self.assertEqual([(m["id"], m["start"], m["count"]) for m in model["members"]], [("signs-a", 0, 1), ("signs-b", 1, 2)])
        self.assertAlmostEqual(model["parts"][0]["center"][0], 1.0, places=2)
        self.assertAlmostEqual(model["parts"][1]["center"][0], 11.0, places=2)
        self.assertEqual(model["vertices"], 108)
        self.assertEqual(set(members[0][0]["properties"]), {"kind"})  # parts and evidence travel in props


class StripSelectionTest(unittest.TestCase):
    def _scene(self, floors, height):
        from shapely.geometry import box as sbox, mapping
        lon0, lat0, kx, ky = 25.0, 54.7, 111320 * 0.5779, 111132
        geo = lambda x0, z0, x1, z1: mapping(sbox(lon0 + x0 / kx, lat0 - z1 / ky, lon0 + x1 / kx, lat0 - z0 / ky))
        building = {"type": "Feature", "id": "building-osm-way-1", "geometry": geo(-20, -10, 20, 10),
                    "properties": {"height_m": height, "floors": floors, "fabric": {"family": "hall", "roof": "flat"}}}
        road = {"type": "Feature", "id": "road-1", "geometry": {"type": "LineString", "coordinates": [
                    [lon0 - 40 / kx, lat0 + 16 / ky], [lon0 + 40 / kx, lat0 + 16 / ky]]},
                "properties": {"kind": "road", "name": "Test g."}}
        return {"bbox": [lon0 - 0.01, lat0 - 0.01, lon0 + 0.01, lat0 + 0.01], "buildings": {"features": [building]},
                "geography": {"features": [road]}, "metrics": {}}

    def test_a_one_storey_supermarket_without_a_strip_is_skipped_not_crashed(self):
        import json
        from pathlib import Path
        from harness.business_signs import compile_signs
        profile = json.loads((Path(__file__).resolve().parents[1] / "configs" / "vilnius-business-signs.json").read_text())
        premise = dict(kind="shop:supermarket", name="IKI Test", brand="IKI", wikidata="Q1653981", level=None,
                       building=True, osm="way/1", lon=25.0, lat=54.7, ring=None, street="Test g.")
        scene = self._scene(floors=1, height=4.0)
        counts = compile_signs(scene, [premise], profile, False, [], form="city")
        self.assertEqual(counts["tier1"] if "tier1" in counts else 0, 0)
        self.assertTrue(any("wall strip" in s["reason"] or "facade" in s["reason"] for s in counts["skipped"]), counts)

    def test_a_failure_names_the_premise_and_its_host(self):
        from unittest import mock
        import json
        from pathlib import Path
        from harness import business_signs
        profile = json.loads((Path(__file__).resolve().parents[1] / "configs" / "vilnius-business-signs.json").read_text())
        premise = dict(kind="shop:supermarket", name="IKI Test", brand="IKI", wikidata="Q1653981", level=None,
                       building=True, osm="way/1", lon=25.0, lat=54.7, ring=None, street="Test g.")
        with mock.patch.object(business_signs, "wall_strips", side_effect=ValueError("boom")):
            with self.assertRaises(RuntimeError) as caught:
                business_signs.compile_signs(self._scene(floors=1, height=4.0), [premise], profile, False, [], form="city")
        self.assertIn("way/1", str(caught.exception))
        self.assertIn("building-osm-way-1", str(caught.exception))

    def test_verified_only_holds_unlisted_shops_and_even_listed_hotels(self):
        import json
        from pathlib import Path
        from harness.business_signs import compile_signs
        profile = json.loads((Path(__file__).resolve().parents[1] / "configs" / "vilnius-business-signs.json").read_text())
        scene = self._scene(floors=4, height=14)
        premises = [dict(kind="tourism:hotel", name="Hotel", osm="way/1"),
                    dict(kind="shop:supermarket", name="Market", osm="node/2")]
        counts = compile_signs(scene, premises, profile, False, [], form="city",
                               retail={"signs": [{"premise": "way/1"}]}, verified_only=True)
        self.assertEqual(counts["lodging_excluded"], 1)
        self.assertEqual(counts["not_verified"], 1)
        self.assertEqual(scene["business_signs"]["features"], [])


if __name__ == "__main__":
    unittest.main()
