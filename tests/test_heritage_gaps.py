from argparse import Namespace
import json
import tempfile
import unittest
from pathlib import Path

from harness.heritage_gaps import command, find_gaps, markdown


def square(lon, lat, d=0.0002):
    return {"type": "Polygon", "coordinates": [[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]}


class HeritageGapsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        atlas, facts = root / "atlas", root / "atlas-facts"
        atlas.mkdir(); facts.mkdir()
        buildings = [
            ("building-a", 25.28, 54.68, {"height_status": "Synthetic"}),                                   # notable, generic -> gap
            ("building-b", 25.281, 54.68, {"roof_plan": {"color": "#aa5533"}}),  # notable, roof plan
            ("building-c", 25.282, 54.68, {}),                                   # notable, modelled
            ("building-d", 25.283, 54.68, {}),                                   # not notable
            ("building-e", 25.40, 54.75, {}),                                    # notable, far away
        ]
        scene = {"buildings": {"features": [
            {"id": i, "geometry": square(x, y), "properties": dict(name=i, footprint_area_m2=400, height_m=12, **extra)}
            for i, x, y, extra in buildings]}, "architecture": [{"target": "building-c"}]}
        (atlas / "detail-w.json").write_text(json.dumps(scene))
        (atlas / "scene.json").write_text(json.dumps({"details": [{"id": "w", "scene": "detail-w.json"}]}))
        things = {i: {"wikidata": {"value": "Q1"}, "name": {"value": i}} for i in ("building-a", "building-b", "building-c", "building-e")}
        things["building-d"] = {"name": {"value": "plain"}}
        (facts / "facts-0-0-x.json").write_text(json.dumps({"things": things}))
        self.atlas, self.facts = atlas, facts

    def tearDown(self):
        self.tmp.cleanup()

    def test_counts_models_roof_plans_and_open_gaps(self):
        report = find_gaps(self.atlas, self.facts)
        self.assertEqual((report["notable"], report["modelled"], report["roof_plans"], report["open"]), (4, 1, 1, 2))
        self.assertEqual({r["id"] for r in report["gaps"]}, {"building-a", "building-e"})

    def test_radius_and_review_close_the_list(self):
        report = find_gaps(self.atlas, self.facts, around=(25.28, 54.68), radius_km=1,
                           reviewed={"building-a": "kept as local context"})
        self.assertEqual(report["open"], 0)
        self.assertEqual(report["reviewed_generic"], 1)
        self.assertIn("kept as local context", markdown(report))

    def test_strict_requires_a_separate_height_review(self):
        path = self.atlas.parent / "reviewed.json"
        args = Namespace(atlas=self.atlas, facts=self.facts, around=(25.28, 54.68), radius_km=1,
                         areas=None, reviewed=path, output=None, markdown=None, strict=True)
        review = {"reason": "Legacy architecture-only reason"}
        path.write_text(json.dumps({"buildings": {"building-a": review}}))
        with self.assertRaisesRegex(SystemExit, "1 synthetic heights without a source or review"):
            command(args)
        review["height_reason"] = "Height reviewed from a local survey"
        path.write_text(json.dumps({"buildings": {"building-a": review}}))
        command(args)

    def test_strict_detects_an_incomplete_facts_bundle(self):
        path = next(self.facts.glob("facts-*.json"))
        contents = json.loads(path.read_text())
        del contents["things"]["building-d"]
        path.write_text(json.dumps(contents))
        args = Namespace(atlas=self.atlas, facts=self.facts, around=None, radius_km=None,
                         areas=None, reviewed=None, output=None, markdown=None, strict=True)
        with self.assertRaisesRegex(SystemExit, "1 buildings without facts"):
            command(args)

    def test_requires_facts_tiles_and_known_windows(self):
        with self.assertRaisesRegex(ValueError, "No facts tiles"):
            find_gaps(self.atlas, self.atlas.parent / "absent")
        with self.assertRaisesRegex(ValueError, "Unknown detailed windows: absent"):
            find_gaps(self.atlas, self.facts, areas={"absent"})


if __name__ == "__main__":
    unittest.main()
