import unittest
import os
from pathlib import Path

from harness.transit_lanes import DEFAULTS, gate, lane_slice, serialise

BUNDLE = Path(os.environ.get("TRANSIT_LANES_BUNDLE", Path(__file__).resolve().parents[1] / "generated" / "vilnius-tiles"))


class LayoutTest(unittest.TestCase):
    def test_assumed_values_are_generic_defaults(self):
        for key in ("change_m", "change_before_m", "pull_in_m", "pull_out_m"):
            self.assertIn(key, DEFAULTS)


@unittest.skipUnless((BUNDLE / "scene.json").is_file(), "needs the built city bundle")
class SliceTest(unittest.TestCase):
    def test_the_green_bridge_slice_passes_its_gate(self):
        stage = lane_slice(BUNDLE, log=lambda *_: None)
        passed, report = gate(stage)
        self.assertTrue(passed, report["first_problems"])
        data = serialise(stage)
        self.assertEqual(data["version"], 2)
        for seq in data["laneSequences"].values():
            ends = []
            for p in seq["pieces"]:
                self.assertEqual(len(p), len(data["pieceLayout"]))  # one fixed layout
                a, b = p[5], p[6]
                if ends:
                    self.assertAlmostEqual(a, ends[-1], places=6)
                ends.append(b)
