import json
import sys
import tempfile
import unittest
from pathlib import Path

from harness.city_bundle import plan, run


class BundlePlanTests(unittest.TestCase):
    def test_the_steps_run_in_the_documented_order_with_facts_last(self):
        steps = plan("vilnius", "/tmp/x.noindex")
        names = [name for name, _, _ in steps]
        self.assertEqual(names, ["transit-match", "build", "far-traffic-table", "far-traffic-lines", "massing",
                                 "reviewed-transit", "facts", "facts-check", "carriageway-gate"])  # the gate only reads
        argv = dict((name, argv) for name, argv, _ in steps)
        self.assertIn("--offline", argv["build"])
        self.assertEqual(argv["far-traffic-lines"][-1], "/tmp/x.noindex/vilnius-tiles")
        self.assertIn("--check", argv["facts-check"])
        self.assertEqual(argv["carriageway-gate"][4], "/tmp/x.noindex/vilnius-tiles")
        self.assertIn("/tmp/x.noindex/vilnius-transit-match/reviewed", argv["carriageway-gate"])
        self.assertNotIn("reviewed-transit", [s[0] for s in plan("west", "/tmp/west")])
        self.assertFalse(any("pack_scene" in " ".join(a) for a in argv.values()))  # packing is never a step

    def test_cache_limit_reaches_only_cached_commands(self):
        for name, argv, _ in plan("vilnius", "/tmp/example", stage_cache_cap=30000000000):
            if name in {"build", "massing", "transit-match"}:
                self.assertEqual(argv[argv.index("--stage-cache-cap") + 1], "30000000000")
            else:
                self.assertNotIn("--stage-cache-cap", argv)

    def test_massing_can_be_left_out(self):
        self.assertNotIn("massing", [n for n, _, _ in plan("vilnius", "/tmp/x", massing=False)])

    def test_the_first_failure_stops_the_run_and_is_recorded(self):
        with tempfile.TemporaryDirectory() as out:
            steps = [("ok", [sys.executable, "-c", "pass"], ""), ("bad", [sys.executable, "-c", "raise SystemExit(3)"], ""),
                     ("never", [sys.executable, "-c", "pass"], "")]
            record = run(steps, out, log=lambda *_: None)
            self.assertEqual(record["failed"], "bad")
            self.assertEqual([s["step"] for s in record["steps"]], ["ok", "bad"])
            self.assertEqual(json.loads((Path(out) / "bundle-run.json").read_text())["steps"][1]["status"], 3)


if __name__ == "__main__":
    unittest.main()


class TimetableFigureTests(unittest.TestCase):
    def test_the_timetable_is_measured_through_the_scene(self):
        from harness.city_bundle import compare_timetables
        with tempfile.TemporaryDirectory() as root:
            tiles = Path(root) / "t"
            tiles.mkdir()
            (tiles / "scene.json").write_text(json.dumps({"liveTransit": {"file": "transit-x.json"}}))
            (tiles / "transit-x.json").write_text(json.dumps({"shapes": {"a": [[0, 0, 0], [1, 1, 1]], "b": [[0, 0, 0]]}}))
            figures = compare_timetables(tiles, Path(root) / "missing")
            self.assertEqual((figures["timetable"]["shapes"], figures["timetable"]["vertices"]), (2, 3))
            self.assertIsNone(figures["previous"])
